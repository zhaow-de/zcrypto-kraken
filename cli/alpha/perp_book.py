"""The perpetuals' book (docs/specs/00185-perps-programme-design.md D3, D4 and D7's clock): weights at boundaries in, hourly
results out, over arrays alone.

Row `r` of an hourly array is the hour that starts `r` hours after `hour0`. A weight, a holding and every result are shares of
a constant book; a cost is bp a side; a funding rate is a share of the position for its hour, positive when a long pays."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np

from cli.alpha.coin_ranking import carried
from cli.alpha.perp_list import Panel, Refusal

FEE, NO_TRADE_BP, GROSS, BOUNDARY_HOURS = 5e-4, 40.0, 2.0, 4
QUIET_HOURS = 24


class Result(NamedTuple):
    """Each per hour and contract, shares of the book; funding is positive when paid."""

    price: np.ndarray
    funding: np.ndarray
    traded: np.ndarray
    crossing: np.ndarray


def fills(panel: Panel) -> np.ndarray:
    """Per hour and contract, the one price a fill and a valuation read: the open of the hour's trade candle, of its mark candle
    where it has no trade candle, the last of either where it has neither; NaN before a contract's first."""
    return carried(np.where(np.isfinite(panel.trade_open), panel.trade_open, panel.mark_open))


def may_trade(panel: Panel, at: np.ndarray) -> np.ndarray:
    """Per decision row of `at` and contract, whether the decision may trade it: not closed, a trade candle in the
    `QUIET_HOURS` before, and the cost of a 1,000 USD order recorded in the hour before at `NO_TRADE_BP` or less. False for
    every contract where fewer than `QUIET_HOURS` rows lie behind the decision."""
    rows = np.maximum(at, QUIET_HOURS)
    candles = np.vstack([np.zeros((1, panel.usd.shape[1]), dtype=np.int64), np.cumsum(panel.usd > 0.0, axis=0)])
    traded = candles[rows] > candles[rows - QUIET_HOURS]
    cost = panel.cost[rows - 1] <= NO_TRADE_BP
    return (at >= QUIET_HOURS)[:, None] & traded & cost & (panel.closed > at[:, None])


def sized(target: np.ndarray, cap: np.ndarray) -> np.ndarray:
    """One decision's weights from its targets: a gross above `GROSS` is scaled to it, each weight is cut to its cap, and where
    any was cut the larger of the long and the short side is scaled down to the smaller."""
    weights = np.asarray(target, dtype=float)
    gross = np.abs(weights).sum()
    if gross > GROSS:
        weights = weights * (GROSS / gross)
    cut = np.clip(weights, -np.asarray(cap), cap)
    if np.any(cut != weights):
        long, short = cut.clip(min=0.0).sum(), -cut.clip(max=0.0).sum()
        if long > short:
            cut = np.where(cut > 0.0, cut * (short / long), cut)
        elif short > long:
            cut = np.where(cut < 0.0, cut * (long / short), cut)
    return cut


def _refuse_unless_runnable(at: np.ndarray, hour0: int, price: np.ndarray, **others: np.ndarray) -> None:
    if price.ndim != 2 or at.ndim != 1:
        raise Refusal(f"the shapes disagree: price {price.shape} is not hours by contracts, or at {at.shape} not a row a decision")
    hours, contracts = price.shape
    wants = {"cost": price.shape, "funding": price.shape, "gone": (contracts,)}
    wants |= dict.fromkeys(("target", "allowed", "cap"), (len(at), contracts))
    wrong = [f"{name} {others[name].shape} for {want}" for name, want in wants.items() if others[name].shape != want]
    if wrong:
        raise Refusal(f"the shapes disagree with price {price.shape} and {len(at)} decisions: {'; '.join(wrong)}")
    if np.any(np.diff(at) <= 0):
        raise Refusal(f"the decisions' rows rise strictly, and row {at[1:][np.diff(at) <= 0][0]} does not")
    if len(at) and not 0 <= at[0] <= at[-1] < hours - 1:
        raise Refusal(f"a decision's row lies in [0, {hours - 1}), the last row closing the book, and {at[0]} to {at[-1]} do not")
    off = at[(hour0 + at) % BOUNDARY_HOURS != 0]
    if len(off):
        raise Refusal(
            f"a decision is made at a boundary, every {BOUNDARY_HOURS} hours from 00:00 UTC, "
            f"and row {off[0]} is hour {(hour0 + off[0]) % 24} of its day"
        )
    unknown = np.count_nonzero(~np.isfinite(others["target"]))
    if unknown:
        raise Refusal(f"a target is a finite weight, and {unknown} are not")
    blind = np.argwhere(others["allowed"] & ~np.isfinite(price[at]))
    if len(blind):
        raise Refusal(f"an allowed trade has no price: row {at[blind[0, 0]]}, contract {blind[0, 1]}, and {len(blind) - 1} more")


def run(
    target: np.ndarray,
    at: np.ndarray,
    *,
    hour0: int,
    price: np.ndarray,
    cost: np.ndarray,
    funding: np.ndarray,
    allowed: np.ndarray,
    cap: np.ndarray,
    gone: np.ndarray,
) -> Result:
    """The book over the rows given, which starts empty and is closed on the last. `target`, `allowed` and `cap` are per
    decision and contract, `at` the decisions' rows, `gone` per contract the first row it is gone.

    Row by row: a holding earns its price's move since the row before and grows by it, a missing price at either end earning
    nothing; a contract gone by the row is closed at `NO_TRADE_BP`; a decision trades each contract `allowed` to its weight
    as `sized`, at `cost`'s bp or `NO_TRADE_BP` where the hour holds none, and leaves the others as they stand; funding is
    charged on the holding after the row's trades, a missing rate at the contract's last and 0 before its first. A contract a
    decision may not trade, whose target is on its holding's side, is sized under a cap no less than its holding, so that the
    other side is not scaled against a cut that cannot happen."""
    _refuse_unless_runnable(at, hour0, price, target=target, allowed=allowed, cap=cap, cost=cost, funding=funding, gone=gone)
    hours, contracts = price.shape
    known = np.isfinite(price[1:]) & np.isfinite(price[:-1])
    move = np.zeros(price.shape)
    move[1:][known] = price[1:][known] / price[:-1][known] - 1.0
    rate = np.nan_to_num(carried(funding))
    bp = np.where(np.isfinite(cost), cost, NO_TRADE_BP)
    decision = {int(row): index for index, row in enumerate(at)}
    earned, paid, traded, crossing = (np.zeros(price.shape) for _ in range(4))
    held = np.zeros(contracts)
    for h in range(hours):
        earned[h] = held * move[h]
        held = held + earned[h]
        closed = np.where(gone <= h, np.abs(held), 0.0)
        held = np.where(gone <= h, 0.0, held)
        wanted = np.zeros(contracts) if h == hours - 1 else held
        if (i := decision.get(h)) is not None:
            kept = ~allowed[i] & (np.sign(target[i]) == np.sign(held))
            c = np.where(kept, np.maximum(cap[i], np.abs(held)), cap[i])
            wanted = np.where(allowed[i], sized(target[i], c), held)
        trade = np.abs(wanted - held)
        traded[h] = closed + trade
        crossing[h] = (closed * NO_TRADE_BP + trade * bp[h]) / 1e4
        held = wanted
        paid[h] = held * rate[h]
    return Result(earned, paid, traded, crossing)


def net(result: Result, *, fee: float, stress: float = 1.0) -> np.ndarray:
    """Per hour and contract. `stress` multiplies the fee and the crossing cost, never funding."""
    return result.price - stress * (fee * result.traded + result.crossing) - result.funding


def daily(x: np.ndarray, hour0: int) -> np.ndarray:
    """`x`'s rows summed by UTC day, per day and contract; a part-day at either end is a day of its own."""
    cuts = np.arange(24 - hour0 % 24, len(x), 24)
    return np.add.reduceat(x, np.r_[0, cuts], axis=0)
