"""The forward recording in this checkout's `data/` is whole to now: `forward_recorder.health` gives no line."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest

from cli.derivatives import forward_recorder
from tests.skip_gates import nothing_found_under

pytestmark = pytest.mark.data


def test_the_forward_recording_is_healthy():
    if nothing_found_under(Path("data"), forward_recorder.SET):
        pytest.skip("data/kraken-futures-forward is absent in this checkout")
    lines = forward_recorder.health(Path("data"), datetime.now(UTC))
    assert lines == [], "\n".join(lines)
