"""The hourly set on this machine is the one frozen on 2026-12-26, and the panel's loader builds the design window of it."""

from __future__ import annotations

import json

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


def test_the_manifest_is_the_frozen_sets():
    manifest = json.loads((substrate_root("kraken-futures-hourly") / "manifest.json").read_text())
    assert manifest["set_sha256"] == SET_SHA256
    assert {name: series["rows"] for name, series in manifest["series"].items()} == ROWS


def test_the_loader_builds_the_design_window():
    # The panel set stands beside the hourly one: both are authored sets of one root.
    panel = perp_panel.load(ObservedReader(substrate_root("kraken-futures-hourly").parent))
    assert (len(panel.contracts), panel.trade_close.shape, panel.cost10.shape) == (345, (21936, 345), (21936, 345))
