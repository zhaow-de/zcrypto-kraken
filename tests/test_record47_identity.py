"""`cli/research/subject_core.py` is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import hashlib
from pathlib import Path

import pytest

from cli.engine.store import PAIR_KEYS, read_store_series
from cli.registry import TrialRegistry
from cli.registry.observed import ObservedReader
from cli.research import subject_core, subjects_p1

pytestmark = pytest.mark.data

_REPO_ROOT = Path(__file__).resolve().parents[1]
_DATA_ROOT = _REPO_ROOT / "data"
_CANONICAL = _DATA_ROOT / "ohlc-full"
_REGISTRY = _REPO_ROOT / "docs" / "reference" / "trial-registry.jsonl"

_RECORD_47 = 47
_DAILY_STAMPS = 4_582
_H4_STAMPS = 27_338
_NET_BARS = 27_337
_EUR_LEGS = 10
_CAP_BREACH_BARS = 1318
_GOVERNOR_ENGAGED_BARS = 7302


@pytest.mark.skipif(not _CANONICAL.is_dir(), reason="data/ohlc-full absent — record 47's identity runs on the data host only")
def test_the_twelve_leg_engine_path_is_record44_crossfreqs_book_on_the_ten_eur_legs(monkeypatch):
    digests = {
        f"{symbol}/{interval}.parquet": hashlib.sha256((_CANONICAL / symbol / f"{interval}.parquet").read_bytes()).hexdigest()
        for symbol in PAIR_KEYS
        for interval in (1440, 240)
    }
    record47 = {r.trial_id: r for r in TrialRegistry(_REGISTRY).records}[_RECORD_47]
    assert digests == record47.datasets["ohlc-full"]["files"]
    assert subject_core._RECORD44_CONFIG.cost_per_side == 0.006

    observed = []
    contract = subjects_p1.select_model_inputs

    def recording(series):
        observed.append(series)
        return contract(series)

    monkeypatch.setattr(subjects_p1, "select_model_inputs", recording)

    identity = subjects_p1._twelve_leg_identity(ObservedReader(_DATA_ROOT), "ohlc-full")

    # What the engine path reads through the observed reader is what the engine's own store reader reads.
    assert len(observed) == 2
    for interval, series in zip((1440, 240), observed, strict=True):
        assert set(series) == set(PAIR_KEYS)
        for symbol in PAIR_KEYS:
            assert series[symbol] == read_store_series(_CANONICAL, symbol, interval), (symbol, interval)

    assert (identity["daily_union_bars"], identity["h4_union_bars"]) == (_DAILY_STAMPS, _H4_STAMPS)
    assert (identity["n_bars_compared_4h"], identity["n_target_rows_compared"]) == (_NET_BARS, _H4_STAMPS * _EUR_LEGS)
    for key in (
        "governed_net_max_abs_diff_vs_record44",
        "ungoverned_net_max_abs_diff_vs_record44",
        "eur_targets_max_abs_diff_vs_record44",
    ):
        assert identity[key] == 0.0, key
    assert (identity["cap_breach_bars"], identity["governor_engaged_bars"]) == (_CAP_BREACH_BARS, _GOVERNOR_ENGAGED_BARS)
    for key in ("g1_grids", "g2_book", "g4_btc_legs_zero", "criterion_identity"):
        assert identity[key] == 1, key
