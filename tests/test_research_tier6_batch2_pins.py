"""Each read record of `cli/research/subjects_tier6_batch2.py`'s `MATCHED` pinned on the real set, which the nightly runs:
the record's union read as its subject reads it, through `cli/research/subject_core.py`'s union read; every tested figure
of each combination its entry lists reproduced at the registered cost by `cli/research/tier6_batch2_control.py`'s
`missed`; and, for a tied entry, its combinations agreeing in every stored figure at both Tier 6 columns, the tie's
agreement read again at the commit each reading's code equals. It builds no combination an entry leaves out, so it does
not show that `MATCHED` is the control's whole outcome, which only the control's `literal` mode set against `MATCHED`
shows. Each path is named here so `infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

from pathlib import Path

import pytest

from cli.registry.observed import ObservedReader
from cli.research import subjects_tier6_batch2
from cli.research import tier6_batch2_control as control
from cli.research.subjects_tier6_batch2 import MATCHED

pytestmark = pytest.mark.data

_DATA_ROOT = Path(__file__).resolve().parents[1] / "data"
_REGISTERED_COST = 0.006


@pytest.mark.skipif(not (_DATA_ROOT / "ohlc-full").is_dir(), reason="data/ohlc-full absent — the pin runs on the data host only")
@pytest.mark.parametrize("record_id", sorted(MATCHED), ids=lambda record_id: f"record-{record_id}")
def test_each_read_records_combinations_reproduce_its_registered_figures(record_id):
    interval = control.INTERVAL_OF[control.GROUP_OF[record_id]]
    reader = ObservedReader(_DATA_ROOT)
    subjects_tier6_batch2._refuse_price_files(reader, "ohlc-full", interval, f"tier6-{record_id}")
    ts, prices = subjects_tier6_batch2._capturing_union(reader, "ohlc-full", interval, None, None, False)
    combinations = MATCHED[record_id]

    inputs = control.record_inputs(record_id, ts, prices, cost_per_side=_REGISTERED_COST)
    for combination in combinations:
        assert control.missed(control.record_figures(record_id, inputs, combination), record_id) == {}, combination

    if len(combinations) > 1:
        for name, cost in control.COLUMN_COSTS.items():
            at = control.record_inputs(record_id, ts, prices, cost_per_side=cost)
            figures = {combination: control.record_figures(record_id, at, combination) for combination in combinations}
            assert control.parted(figures, record_id) == (), name
