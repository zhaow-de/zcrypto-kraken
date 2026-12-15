"""The short side's compute: trial 1's short (docs/specs/00177-short-side-trial-design.md D3-D5), the adopted A2 arms' own short
direction on the core tier while A1's confirmed-bear state holds on BTC, record 47's book carrying it, and its pricings; and
beside it the held short (docs/specs/00179-short-side-hold-design.md D1), that short held through a bear until one of its exits.

A position is a fraction of NAV in EUR notional held over return index k, from close k to close k + 1."""

from __future__ import annotations

import math
from collections.abc import Mapping, Sequence
from datetime import datetime, timedelta
from itertools import accumulate
from typing import NamedTuple

from cli.alpha.b4 import _check_lengths, shortfall_carry
from cli.alpha.errors import AlphaError
from cli.portfolio.crossfreq import daily_cadence_governor
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig, apply_whole_book_limits
from cli.risk import apply_position_caps

_BAR = timedelta(hours=4)


def short_sleeve(arms: Sequence[Mapping[str, list[float]]], state: list[bool], *, core: tuple[str, ...]) -> dict[str, list[float]]:
    """Per asset, the mean over `arms` of each arm's short part at the return indices `state` holds, for the `core` assets
    alone; 0.0 everywhere else."""
    n = len(state)
    return {
        a: [math.fsum(min(0.0, arm[a][k]) for arm in arms) / len(arms) if state[k] and a in core else 0.0 for k in range(n)]
        for a in arms[0]
    }


def book_positions(
    sleeves: Mapping[str, Mapping[str, list[float]]], short: Mapping[str, list[float]], *, config: CrossfreqSystemConfig
) -> dict[str, list[float]]:
    """Record 47's fixed-third combination with `short` added to its A2 sleeve, then the builder's per-asset caps and
    whole-book limits."""
    n = _check_lengths(short)
    third = 1 / 3
    combined = {
        a: [
            third * sleeves["B"][a][k] + third * sleeves["A1"][a][k] + third * (sleeves["A2"][a][k] + short[a][k]) for k in range(n)
        ]
        for a in config.assets
    }
    return apply_whole_book_limits(apply_position_caps(combined, long_cap=config.long_cap, short_cap=config.short_cap))


def short_part(positions: Mapping[str, list[float]]) -> dict[str, list[float]]:
    return {a: [max(0.0, -p) for p in series] for a, series in positions.items()}


def funding_by_index(prints_ts: list[datetime], prints_rate: list[float], h4_ts: list[datetime]) -> list[float | None]:
    """Per return index k, the sum of the funding rates settled after close k and at or before close k + 1, a print's
    stamp truncated to its hour; None at an index whose close k + 1 lies before the series' first print."""
    hours = [t.replace(minute=0, second=0, microsecond=0) for t in prints_ts]
    if not hours:
        raise AlphaError("a funding series must hold at least one print")
    if any(b <= a for a, b in zip(hours, hours[1:])):
        raise AlphaError("funding prints must be strictly increasing by the hour")
    out: list[float | None] = []
    j = 0
    for k in range(len(h4_ts) - 1):
        lo, hi = h4_ts[k] + _BAR, h4_ts[k + 1] + _BAR
        while j < len(hours) and hours[j] <= lo:
            j += 1
        i = j
        while i < len(hours) and hours[i] <= hi:
            i += 1
        out.append(None if hi < hours[0] else math.fsum(prints_rate[j:i]))
        j = i
    return out


def book_net(
    positions: Mapping[str, list[float]],
    returns: Mapping[str, list[float]],
    day_index: list[int],
    *,
    config: CrossfreqSystemConfig,
    short_cost: float,
    carry: Mapping[str, float],
    funding: Mapping[str, list[float | None]],
    stress: float = 1.0,
) -> tuple[list[float], list[float]]:
    """The book's ungoverned and governed net returns. Each asset's long part pays `config.cost_per_side` on its turnover
    from flat and its short part `short_cost`; a short part pays `carry[asset]` per bar and on each increase
    (`shortfall_carry`) and receives `funding[asset]` on its size, an index with no funding reading 0.0. `stress` multiplies
    every charge and no receipt; `day_index` is the builder's, one row longer than the returns."""
    n = _check_lengths(positions)
    shorts = short_part(positions)
    borrow = {a: shortfall_carry(shorts[a], rate=stress * rate) for a, rate in carry.items()}
    long_cost = stress * config.cost_per_side
    net: list[float] = []
    prev_long = dict.fromkeys(config.assets, 0.0)
    prev_short = dict.fromkeys(config.assets, 0.0)
    for k in range(n):
        gross, long_turnover, short_turnover, charges = 0.0, 0.0, 0.0, 0.0
        for a in config.assets:
            p = positions[a][k]
            long, short = max(0.0, p), shorts[a][k]
            gross += p * returns[a][k]
            long_turnover += abs(long - prev_long[a])
            short_turnover += abs(short - prev_short[a])
            prev_long[a], prev_short[a] = long, short
            if short:
                received = short * (funding[a][k] or 0.0) if a in funding else 0.0
                charges += (borrow[a][k] if a in borrow else 0.0) - (received if received >= 0 else stress * received)
        net.append(gross - long_turnover * long_cost - short_turnover * (stress * short_cost) - charges)
    multipliers = daily_cadence_governor([*net, 0.0], day_index, config=config.governor)
    return net, [multipliers[k] * net[k] for k in range(n)]


def spells(flags: list[bool]) -> list[tuple[int, int]]:
    """The maximal runs of True, each as (first index, one past its last)."""
    out, start = [], None
    for k, flag in enumerate([*flags, False]):
        if flag and start is None:
            start = k
        elif not flag and start is not None:
            out.append((start, k))
            start = None
    return out


def worst_rally(closes: list[float | None], short: list[float]) -> float:
    """Over the spells an asset is held short, the largest rise of its close from a close inside the spell to a later
    close the spell still holds into; 0.0 when none rises. `closes` is one longer than `short`, whose entries are sizes,
    as `short_part` gives them."""
    worst = 0.0
    for start, end in spells([s > 0 for s in short]):
        low = None
        for c in closes[start : end + 1]:
            if c is not None:
                worst = max(worst, c / low - 1) if low is not None else worst
                low = c if low is None else min(low, c)
    return worst


class Hold(NamedTuple):
    """One asset's held short, from close `opened` to close `covered`, where it is flat again."""

    asset: str
    opened: int
    covered: int
    exit: str  # "bear", "hard" or "time"; "open" for a short still held at the series' end


def bears(state: list[bool], *, quiet: int) -> list[tuple[int, int]]:
    """Each bear as (first close, the close it ends at): the close completing `quiet` consecutive closes without the state,
    or the series' length for a bear still open there."""
    merged: list[list[int]] = []
    for start, lapse in spells(state):
        if merged and start - merged[-1][1] < quiet:
            merged[-1][1] = lapse
        else:
            merged.append([start, lapse])
    return [(start, min(len(state), lapse + quiet - 1)) for start, lapse in merged]


def held_short(
    sleeve: Mapping[str, list[float]], closes: Mapping[str, list[float | None]], spans: list[tuple[int, int]], *, horizon: int
) -> tuple[dict[str, list[float]], list[Hold]]:
    """`sleeve` held from its first negative close in each bear of `spans` at its deepest value since, until the bear ends,
    a close above the highest of the `horizon` closes before it, or a `horizon`-th close not below the opening close, read
    in that order; and the holds. An absent close reads as the last present one."""
    n = _check_lengths(sleeve)
    held = {a: [0.0] * n for a in sleeve}
    holds = []
    for a, depths in sleeve.items():
        seen = list(accumulate(closes[a], lambda last, c: last if c is None else c))
        for first, end in spans:
            opened = next((k for k in range(first, end) if depths[k] < 0), None)
            if opened is None:
                continue
            k, depth, why = opened, 0.0, None
            while why is None:
                if k == end:
                    why = "bear" if end < n else "open"
                elif k > opened and seen[k] > max(c for c in seen[max(0, k - horizon) : k] if c is not None):
                    why = "hard"
                elif k == opened + horizon and seen[k] >= seen[opened]:
                    why = "time"
                else:
                    depth = min(depth, depths[k])
                    held[a][k] = depth
                    k += 1
            holds.append(Hold(a, opened, k, why))
    return held, holds
