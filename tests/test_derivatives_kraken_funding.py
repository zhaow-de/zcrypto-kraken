import hashlib
import json
from datetime import UTC, datetime, timedelta

import polars as pl
import pytest

from cli.derivatives.errors import DerivativesError
from cli.derivatives.kraken_funding import freeze_kraken_funding
from cli.registry.observed import ObservedReader

_SOURCE = "https://example.test/historical-funding-rates?symbol=<symbol>"
_FIRST = datetime(2025, 12, 10, 9, tzinfo=UTC)


def _rate(hour, relative):
    stamp = f"{_FIRST + timedelta(hours=hour):%Y-%m-%dT%H:%M:%SZ}"
    return {"timestamp": stamp, "fundingRate": 46722.19 * relative, "relativeFundingRate": relative}


def _save(path, rates):
    path.write_text(json.dumps({"rates": rates, "result": "success"}))
    return path


def _freeze(raw, out):
    return freeze_kraken_funding(raw, out, written_at="2026-12-11T13:19:00+00:00", source=_SOURCE)


def test_a_saved_answer_freezes_once_with_its_lone_missing_hour_named(tmp_path):
    rates = [_rate(hour, 1e-5 * (hour - 3)) for hour in range(48) if hour != 5]
    raw = _save(tmp_path / "funding-PF_XBTUSD.json", rates)
    root = tmp_path / "data"
    out = root / "kraken-test"

    manifest = _freeze({"PF_XBTUSD": raw}, out)

    reader = ObservedReader(root)
    window = ("2025-12-10T11:00:00+00:00", "2025-12-10T16:59:59+00:00")
    frame = reader.read_series("kraken-test", "PF_XBTUSD/funding.parquet", window=window)
    assert frame.schema == {"ts": pl.Datetime("us", "UTC"), "funding_rate": pl.Float64, "interval_hours": pl.Int64}
    assert frame["ts"].dt.hour().to_list() == [11, 12, 13, 14, 16]
    assert frame["funding_rate"].to_list() == pytest.approx([-2e-5, -1e-5, 0.0, 1e-5, 3e-5])
    assert frame["interval_hours"].to_list() == [1] * 5
    assert reader.vouched_status() == {"kraken-test": "checked (1 vouched hashes)"}
    assert json.loads((out / "manifest.json").read_text()) == manifest
    assert manifest["provenance"] == {
        "source": _SOURCE,
        "raw_sha256": {"funding-PF_XBTUSD.json": hashlib.sha256(raw.read_bytes()).hexdigest()},
        "missing_hours": {"PF_XBTUSD": ["2025-12-10T15:00:00+00:00"]},
    }

    with pytest.raises(DerivativesError, match="written once"):
        _freeze({"PF_XBTUSD": raw}, out)

    del rates[5]  # the rate after the hole
    _save(raw, rates)
    good = _save(tmp_path / "funding-PF_ETHUSD.json", [_rate(0, 1e-5)])
    with pytest.raises(DerivativesError, match="funding-PF_XBTUSD.json.* neither one hour nor two after 2025-12-10 13:00"):
        _freeze({"PF_ETHUSD": good, "PF_XBTUSD": raw}, root / "kraken-test-2")
    assert not (root / "kraken-test-2").exists()


@pytest.mark.parametrize(
    "rates, reason",
    [
        ([], "holds no rate"),
        (None, "not a funding answer: 'NoneType' object is not iterable"),
        ([{"timestamp": "2025-12-10T09:00:00Z"}], "not a funding answer: 'relativeFundingRate'"),
        ([_rate(0, 1e-5), _rate(1, float("nan"))], "stamped 2025-12-10 10:00:00.* is not finite"),
        ([_rate(0, 1e-5) | {"timestamp": "2025-12-10T09:00:00"}], "2025-12-10T09:00:00 carries no offset"),
    ],
)
def test_an_answer_that_cannot_be_frozen_is_refused_by_name(tmp_path, rates, reason):
    with pytest.raises(DerivativesError, match=f"funding-PF_XBTUSD.json.* {reason}"):
        _freeze({"PF_XBTUSD": _save(tmp_path / "funding-PF_XBTUSD.json", rates)}, tmp_path / "out")
    assert not (tmp_path / "out").exists()
