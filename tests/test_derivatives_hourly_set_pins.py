"""The hourly set on this machine is the frozen one, and the panel's loader builds the whole panel from it."""

from __future__ import annotations

import json

import numpy as np
import pytest

from cli.derivatives import perp_panel
from cli.registry.observed import ObservedReader
from tests.skip_gates import substrate_absent, substrate_root

pytestmark = [
    pytest.mark.data,
    pytest.mark.skipif(substrate_absent("kraken-futures-hourly"), reason="kraken-futures-hourly substrate absent"),
]

SET_SHA256 = "017df8c46a78c9731349549490b27e56132a8acfde0c75cf7404a4937ec61f0e"
ROWS = {"trade.parquet": 3334714, "mark.parquet": 5483470, "cost10.parquet": 3611526}
# The cells of the panel each series fills: its rows from 2023-09-30 on.
FILLED = {"trade_close": 2798768, "mark_close": 4553328, "cost10": 3611526}


def test_the_manifest_is_the_frozen_sets():
    manifest = json.loads((substrate_root("kraken-futures-hourly") / "manifest.json").read_text())
    assert manifest["set_sha256"] == SET_SHA256
    assert {name: series["rows"] for name, series in manifest["series"].items()} == ROWS


def test_the_loader_fills_the_whole_panel_from_the_set():
    # The panel set stands beside the hourly one: both are authored sets of one root.
    panel = perp_panel.load(ObservedReader(substrate_root("kraken-futures-hourly").parent))
    assert (len(panel.contracts), panel.trade_close.shape, panel.cost10.shape) == (345, (21936, 345), (21936, 345))
    assert {name: int(np.isfinite(getattr(panel, name)).sum()) for name in FILLED} == FILLED
