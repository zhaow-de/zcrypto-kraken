"""The book's last two proofs, each through `simulate`: a signal planted in the hour after each decision is found, and the
same rule on returns that hold none reads as nothing."""

from __future__ import annotations

import numpy as np
import pytest

from cli.alpha import perp_book as pb
from cli.alpha import perp_lines
from cli.alpha.perp_list import NEVER, Panel

HOURS, CONTRACTS = 240 * 24 + 1, 20
_NAMES = tuple(f"PF_{letter * 3}USD" for letter in "ABCDEFGHIJKLMNOPQRST")


def _rule(inputs: dict, at: np.ndarray) -> np.ndarray:
    s = inputs["signal"][at - 1]
    return 2 * s / np.abs(s).sum(1, keepdims=True)


def _try(seed: int, *, planted: bool) -> tuple[Panel, pb.Result]:
    """A book of gross 2 on a signal drawn afresh at every boundary and stored in the hour before it; `planted` adds 0.002
    of the signal to the return of the hour after the decision's. Every contract is listed from the first month start,
    row 744, and no cap binds."""
    rng = np.random.default_rng(seed)
    r = rng.normal(0, 0.002, (HOURS, CONTRACTS))
    r[0] = 0.0
    at = np.arange(24, HOURS - 1, 4)
    s = rng.normal(size=(len(at), CONTRACTS))
    if planted:
        r[at + 1] += 0.002 * s
    signal = np.full((HOURS, CONTRACTS), np.nan)
    signal[at - 1] = s
    price = 100 * np.cumprod(1 + r, axis=0)
    panel = Panel(
        hour0=473_352,
        contracts=_NAMES,
        opened=np.full(CONTRACTS, -2400, dtype=np.int64),
        closed=np.full(CONTRACTS, NEVER, dtype=np.int64),
        trade_open=price,
        trade_close=price,
        usd=np.full((HOURS, CONTRACTS), 5_000_000.0),
        mark_open=price,
        mark_close=price,
        cost=np.full((HOURS, CONTRACTS), 5.0),
        cost10=np.full((HOURS, CONTRACTS), 5.0),
        funding=np.zeros((HOURS, CONTRACTS)),
    )
    return panel, pb.simulate(panel, _rule, {"signal": signal}, at)


def test_a_planted_signal_is_found():
    panel, result = _try(0, planted=True)
    assert not result.traded[:744].any()
    assert result.traded[744].all()
    net = pb.daily(pb.net(result, fee=pb.FEE), panel.hour0).sum(axis=1)
    assert perp_lines.t_stats(net)[1] > 10
    assert net.sum() > 0


@pytest.mark.parametrize("seed", range(5))
def test_a_null_reads_as_nothing(seed: int):
    panel, result = _try(seed, planted=False)
    assert result.traded[744].all()
    price = pb.daily(result.price, panel.hour0).sum(axis=1)
    assert abs(perp_lines.t_stats(price)[1]) < 3
    assert pb.net(result, fee=pb.FEE).sum() < 0
