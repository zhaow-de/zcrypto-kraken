"""What more than one test file reads of the perpetuals': the panel no line of the list refuses."""

from __future__ import annotations

import numpy as np

from cli.alpha.perp_list import NEVER, Panel


def flat_panel(days: int = 120, names: tuple[str, ...] = ("PF_AAAUSD", "PF_BBBUSD", "PF_CCCUSD"), hour0: int = 473_352) -> Panel:
    """`days` whole days from `hour0`, 2024-01-01T00:00Z by default, of contracts long open and never closed. The two costs
    differ, so that a reader of the wrong one fails the case of the right one."""
    shape = (days * 24, len(names))
    return Panel(
        hour0=hour0,
        contracts=names,
        opened=np.full(len(names), -2400, dtype=np.int64),
        closed=np.full(len(names), NEVER, dtype=np.int64),
        trade_open=np.full(shape, 100.0),
        trade_close=np.full(shape, 100.0),
        usd=np.full(shape, 50_000.0),
        mark_open=np.full(shape, 100.0),
        mark_close=np.full(shape, 100.0),
        cost=np.full(shape, 5.0),
        cost10=np.full(shape, 10.0),
        funding=np.full(shape, 1e-5),
    )
