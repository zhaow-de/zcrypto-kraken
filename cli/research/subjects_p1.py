"""P1's subjects beside the frozen `cli/research/subjects.py`, which merges `P1_SUBJECTS` into its registry: record 44's
cross-frequency book (`record44-crossfreq`), record 33's one-sleeve combined system (`record33-combined`), and record
47's book revalidated as of a day (`p1-revalidation`, `p1-revalidation-2`) and re-priced at the fee and spread the owner
picked (`p1-reprice`)."""

from __future__ import annotations

from dataclasses import replace

# Bound so the subject contract can patch it on this module; no build here reads it.
from cli.alpha.killbar import a1_kill_bar
from cli.portfolio.builder import CombinedSystemConfig, build_combined_system
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig
from cli.portfolio.record44_legs import benchmark_4h_net_of_cost
from cli.portfolio.repricing import METRIC_KEYS as REPRICING_KEYS
from cli.portfolio.repricing import RepricingError, repricing_metrics, repricing_verdict
from cli.portfolio.revalidation import (
    BENCH_COST_PER_SIDE,
    METRIC_KEYS,
    RevalidationError,
    revalidation_metrics,
    revalidation_verdict,
)
from cli.registry.observed import ObservedReader
from cli.research.subject_core import (
    _ASSETS,
    _RECORD33_CONFIG,
    _RECORD44_CONFIG,
    PPY_4H,
    PPY_DAILY,
    Subject,
    SubjectError,
    _b2_over,
    _capturing_union,
    _crossfreq_book,
    _crossfreq_inputs,
)
from cli.validation import sharpe


def _build_crossfreq(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    *_, result = _crossfreq_book(reader, dataset, window, as_of, accept_holes)
    return {
        "ann_sharpe_noc": sharpe(result.governed_net, periods_per_year=PPY_4H),
        "per_period_sharpe_4h": sharpe(result.governed_net),
        "ann_sharpe_ungoverned": sharpe(result.ungoverned_net, periods_per_year=PPY_4H),
        "cap_breach_bars": result.cap_breach_bars,
        "governor_engaged_bars": result.governor_engaged_bars,
        "n_periods": result.n_periods,
    }


def _build_combined(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    config: CombinedSystemConfig = _RECORD33_CONFIG,
) -> dict:
    _, daily_prices = _capturing_union(reader, dataset, 1440, window, as_of, accept_holes)
    result = build_combined_system(daily_prices, config=config)
    return {
        "ann_sharpe_noc": sharpe(result.net_of_cost, periods_per_year=PPY_DAILY),
        "per_period_sharpe": sharpe(result.net_of_cost),
        "bench_ann_sharpe": sharpe(result.benchmark_net_of_cost, periods_per_year=PPY_DAILY),
        "cap_breach_bars": result.cap_breach_bars,
        "n_periods": result.n_periods,
    }


# docs/specs/00152 D7: P1's true count with this record.
_P1_REVALIDATION_N_TRIALS = 6


def _build_p1_revalidation(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
) -> dict:
    if window is not None:
        raise SubjectError(
            f"{_b2_over('p1-revalidation', window)}: it scores a slice of the full build, so it reads no window; drop --window"
        )
    *_, h4_ts, h4_prices, result = _crossfreq_book(reader, dataset, None, as_of, accept_holes)
    bench = benchmark_4h_net_of_cost(h4_prices, cost_per_side=BENCH_COST_PER_SIDE)
    try:
        return revalidation_metrics(result.governed_net, result.ungoverned_net, bench, h4_ts, n_trials=_P1_REVALIDATION_N_TRIALS)
    except RevalidationError as exc:
        raise SubjectError(f"{_b2_over('p1-revalidation', None)} of {dataset}: {exc}") from exc


# docs/specs/00154 D7: P1's true count with this record.
_P1_REPRICE_N_TRIALS = 7
# docs/specs/00154 D3's pick, a-rung2-box.
_P1_REPRICE_CONFIG = replace(_RECORD44_CONFIG, fee_per_side=0.004124, spread_per_side=0.0020)


def _build_p1_reprice(
    reader: ObservedReader,
    dataset: str,
    window: tuple[str, str] | None,
    as_of: str | None = None,
    accept_holes: bool = False,
    *,
    basis: CrossfreqSystemConfig = _P1_REPRICE_CONFIG,
    registered: CrossfreqSystemConfig = _RECORD44_CONFIG,
) -> dict:
    if window is not None:
        raise SubjectError(
            f"{_b2_over('p1-reprice', window)}: it rebuilds record 47's book over the full history, so it reads no window; "
            "drop --window"
        )
    try:
        return repricing_metrics(
            *_crossfreq_inputs(reader, dataset, None, as_of, accept_holes),
            registered=registered,
            basis=basis,
            n_trials=_P1_REPRICE_N_TRIALS,
        )
    except RepricingError as exc:
        raise SubjectError(f"{_b2_over('p1-reprice', None)} of {dataset}: {exc}") from exc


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
    "record44-crossfreq": Subject(
        "record44-crossfreq",
        (1440, 240),
        _ASSETS,
        _build_crossfreq,
        spec="docs/specs/00038-cross-frequency-combination-design.md",
        metric_keys=frozenset(
            {
                "ann_sharpe_noc",
                "per_period_sharpe_4h",
                "ann_sharpe_ungoverned",
                "cap_breach_bars",
                "governor_engaged_bars",
                "n_periods",
            }
        ),
    ),
    "record33-combined": Subject(
        "record33-combined",
        (1440,),
        _ASSETS,
        _build_combined,
        spec="docs/specs/00035-combination-trial-design.md",
        metric_keys=frozenset({"ann_sharpe_noc", "per_period_sharpe", "bench_ann_sharpe", "cap_breach_bars", "n_periods"}),
    ),
    "p1-revalidation": Subject(
        "p1-revalidation",
        (1440, 240),
        _ASSETS,
        _build_p1_revalidation,
        spec="docs/specs/00152-deployable-revalidation-design.md",
        metric_keys=METRIC_KEYS,
        seeds=(),
        verdict=revalidation_verdict,
        no_verdict=(
            "instrument finding: the read's in-sample prefix does not rebuild record 47's book, 27337 returns at Sharpe 1.5609; "
            "no verdict, the trial unspent"
        ),
        family="P1",
        n_trials=_P1_REVALIDATION_N_TRIALS,
    ),
    "p1-reprice": Subject(
        "p1-reprice",
        (1440, 240),
        _ASSETS,
        _build_p1_reprice,
        spec="docs/specs/00154-cost-basis-repricing-design.md",
        metric_keys=REPRICING_KEYS,
        seeds=(42, 7, 1234),
        verdict=repricing_verdict,
        no_verdict=(
            "instrument finding: the data does not rebuild record 47's book at its registered cost, 27337 returns at Sharpe "
            "1.5609; no verdict, the trial unspent"
        ),
        family="P1",
        n_trials=_P1_REPRICE_N_TRIALS,
    ),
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
