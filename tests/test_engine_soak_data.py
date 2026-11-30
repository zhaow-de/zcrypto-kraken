"""The soak cases that read a real dataset or the journal mirror, each gated on it, apart from
`tests/test_engine_soak.py` so a `-m "not data"` run deselects these four alone.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest

import cli.engine.soak as soak
from cli.engine.journal import from_json
from cli.engine.soak import instrument_self_check, realized_internals
from cli.portfolio.crossfreq_system import CrossfreqSystemConfig

pytestmark = pytest.mark.data


@pytest.mark.skipif(not Path("data/ohlc-full/BTC/EUR/240.parquet").exists(), reason="canonical data/ohlc-full absent")
def test_build_null_on_real_canonical():
    from cli.engine.soak import build_null

    ns = build_null(Path("data/ohlc-full"), fee=0.006)
    assert ns.reconcile_ok is True
    assert ns.n_periods > 1000 and len(ns.net_live) == ns.n_periods
    assert len(ns.weights) == ns.n_periods and set(ns.weights[0]) == set(ns.assets)
    assert len(ns.governed_net) == ns.n_periods
    assert ns.cap_breach_bars >= 0
    assert len(ns.cap_breach) == ns.n_periods

    # The cut over a real panel, read back off the loader rather than written as an index or a date, which
    # the basket's next change falsifies: every leg is priced at the first retained bar, one is not before it.
    _daily_prices, _daily_ts, h4_prices, h4_ts = soak._load_canonical(Path("data/ohlc-full"))
    k = len(h4_ts) - 1 - ns.n_periods  # the builder's n_periods is len(h4_ts) - 1, so this is the cut
    assert k > 0
    assets = CrossfreqSystemConfig().assets
    assert all(h4_prices[a][k] is not None and math.isfinite(h4_prices[a][k]) for a in assets)
    assert any(h4_prices[a][k - 1] is None or not math.isfinite(h4_prices[a][k - 1]) for a in assets)


@pytest.mark.skipif(not Path("data/ohlc-full/BTC/EUR/240.parquet").exists(), reason="canonical data/ohlc-full absent")
def test_instrument_self_check_reproduces_the_deployable_record():
    ok, msg = instrument_self_check(Path("data/ohlc-full"), Path("docs/reference/trial-registry.jsonl"))
    # The frozen build must reproduce record 47's exact integer diagnostics: the /BTC legs carry
    # structural zero, so widening the basket to twelve legs moves no number the builder produces.
    assert ok is True, msg


@pytest.mark.skipif(not Path("data/ohlc-full/BTC/EUR/240.parquet").exists(), reason="canonical data/ohlc-full absent")
def test_instrument_self_check_flags_mismatch(monkeypatch):
    monkeypatch.setattr(
        soak,
        "_instrument_expectations",
        lambda registry_path: {"governor_engaged_bars": -1, "cap_breach_bars": -1},
    )
    ok, msg = instrument_self_check(Path("data/ohlc-full"), Path("docs/reference/trial-registry.jsonl"))
    assert ok is False and "governor_engaged_bars" in msg


@pytest.mark.skipif(not Path("/mnt/zhao-crypto/engine-journal").exists(), reason="ops journal mirror absent")
def test_realized_internals_on_real_journal():
    from cli.engine.command import _journal_artifacts, _snapshot_reader

    journal_dir = Path("/mnt/zhao-crypto/engine-journal")
    arts = _journal_artifacts(journal_dir, "*", "cycle-*.json")
    records = sorted((from_json(p.read_text()) for _, p in arts), key=lambda r: r.cycle_ts)
    latest = records[-1]
    scored = records[:-1]  # every scored cycle in the window, excluding latest -- D2 is window-wide
    reader = _snapshot_reader(journal_dir)

    ri = realized_internals(scored, latest, reader)
    assert ri.available is True, ri.reason
    assert ri.identity_ok is True, ri.identity_detail
    assert ri.cap_consistent is True, ri.cap_detail
    assert len(ri.mult_by_cycle) == len(records) - 1
    for rec in scored:
        assert rec.cycle_ts in ri.mult_by_cycle
        assert 0.0 <= ri.mult_by_cycle[rec.cycle_ts] <= 1.0
