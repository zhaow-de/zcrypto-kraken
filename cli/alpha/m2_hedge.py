"""The second try of family M2 (docs/specs/00188-m2-second-try-design.md), over a `perp_list.Panel`'s arrays alone; a weight
and a result are shares of a constant book."""

from __future__ import annotations

import numpy as np

from cli.alpha import perp_list
from cli.alpha.coin_ranking import carried

BTC = "PF_XBTUSD"
STEP = 168
FEWEST = 10


def decisions(panel: perp_list.Panel) -> np.ndarray:
    """The decisions' rows, rising: every `STEP` hours from the panel's first month start, and the first hour of each month
    whose list holds fewer than `FEWEST`; none after the row before the panel's last."""
    months = perp_list.month_rows(panel)
    if not months:
        raise perp_list.Refusal(f"the panel holds no month start with {perp_list.WINDOW_HOURS} hours behind it, so no decision")
    last = len(panel.usd) - 1
    weekly = np.arange(months[0], last, STEP, dtype=np.int64)
    short = [row for row in months if row < last and perp_list.month_list(panel, row).sum() < FEWEST]
    return np.union1d(weekly, np.array(short, dtype=np.int64))


def inputs(panel: perp_list.Panel) -> dict[str, np.ndarray]:
    """The rule's three arrays, each per hour and contract. `close`: the hour's trade close, else its mark close, else the
    last earlier of either, NaN before a contract's first. Row `r` of `listed` is the list of the month that holds row
    `r + 1`, and of `standing` whether the contract's closing row is after `r + 1`, so that row `a - 1` holds the list and
    the standing of a decision at row `a`."""
    hours = len(panel.usd)
    ahead = np.arange(hours) + 1
    return {
        "close": carried(np.where(np.isfinite(panel.trade_close), panel.trade_close, panel.mark_close)),
        "listed": perp_list.listed(panel, np.minimum(ahead, hours - 1)),
        "standing": panel.closed > ahead[:, None],
    }


def column(panel: perp_list.Panel) -> int:
    """The place of `BTC` among the panel's contracts."""
    if BTC not in panel.contracts:
        raise perp_list.Refusal(f"the panel holds no {BTC}, the contract every move is measured against")
    return panel.contracts.index(BTC)
