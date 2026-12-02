"""P1's subjects beside the frozen `cli/research/subjects.py`, which merges `P1_SUBJECTS` into its registry before
`C3_SUBJECTS`: record 47's book revalidated as of a later day, built through `cli/research/subject_core.py`."""

from __future__ import annotations

# Bound so the subject contract can patch it on this module; no build here reads it.
from cli.alpha.killbar import a1_kill_bar
from cli.portfolio.record44_legs import benchmark_4h_net_of_cost
from cli.portfolio.revalidation import (
    BENCH_COST_PER_SIDE,
    METRIC_KEYS,
    RevalidationError,
    revalidation_metrics,
    revalidation_verdict,
)
from cli.registry.observed import ObservedReader
from cli.research.subject_core import _RECORD44_CONFIG, Subject, SubjectError, _b2_over, _crossfreq_book

# docs/specs/00173 D3: P1's true count with this record.
_P1_REVALIDATION_2_N_TRIALS = 8


def _build_p1_revalidation_2(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    if window is not None:
        raise SubjectError(
            f"{_b2_over('p1-revalidation-2', window)}: it scores a slice of the full build, so it reads no window; drop --window"
        )
    *_, h4_ts, h4_prices, result = _crossfreq_book(reader, dataset, None, as_of, accept_holes)
    bench = benchmark_4h_net_of_cost(h4_prices, cost_per_side=BENCH_COST_PER_SIDE)
    try:
        return revalidation_metrics(result.governed_net, result.ungoverned_net, bench, h4_ts, n_trials=_P1_REVALIDATION_2_N_TRIALS)
    except RevalidationError as exc:
        raise SubjectError(f"{_b2_over('p1-revalidation-2', None)} of {dataset}: {exc}") from exc


P1_SUBJECTS: dict[str, Subject] = {
    "p1-revalidation-2": Subject(
        "p1-revalidation-2",
        (1440, 240),
        _RECORD44_CONFIG.assets,
        _build_p1_revalidation_2,
        spec="docs/specs/00173-p1-revalidation-2-design.md",
        metric_keys=METRIC_KEYS,
        seeds=(),
        verdict=revalidation_verdict,
        no_verdict=(
            "instrument finding: the read's in-sample prefix does not rebuild record 47's book, 27337 returns at Sharpe 1.5609; "
            "no verdict, the trial unspent"
        ),
        family="P1",
        n_trials=_P1_REVALIDATION_2_N_TRIALS,
    ),
}
