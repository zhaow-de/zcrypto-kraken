import copy
import hashlib
import json
import zipfile
from datetime import UTC, date, datetime, timedelta

import polars as pl
import pytest

from cli.derivatives.errors import DerivativesError
from cli.derivatives.ranking_sets import freeze_futures_panel, freeze_usd_daily
from cli.registry.observed import ObservedReader

_WRITTEN_AT = "2026-12-17T00:00:00+00:00"
_HOUR = timedelta(hours=1)
_NEW_YEAR = datetime(2026, 1, 1, tzinfo=UTC)
_LAST_DAY = datetime(2026, 3, 31, tzinfo=UTC)
_BTC, _CCC, _DDD, _EEE = "PF_BTCUSD", "PF_CCCUSD", "PF_DDDUSD", "PF_EEEUSD"


def _sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _zip(path, entries):
    with zipfile.ZipFile(path, "w") as z:
        for name, text in entries.items():
            z.writestr(name, text)
    return path


def _daily(archives, out):
    return freeze_usd_daily(archives, out, written_at=_WRITTEN_AT, source="a made-up archive")


def test_the_daily_set_holds_every_usd_pair_and_the_later_archives_telling(tmp_path):
    row = "1767225600,1.0,2.0,0.5,1.5,10.0,7\n"
    base = _zip(
        tmp_path / "z-base.zip",
        {
            "master/BBBUSD_1440.csv": "1767139200,20.0,25.0,15.0,22.0,3.0,1\n",
            "master/AAAUSD_1440.csv": "1767052800,1.0,2.0,0.5,1.5,10.0,7\n"
            "1767139200,1.5,2.5,1.0,2.0,11.0,8\n"
            "1767225600,2.0,3.0,1.25,2.25,12.0,9\n",
            "master/EMPTYUSD_1440.csv": "",
            "master/AAAUSD_60.csv": row,
            "master/AAAEUR_1440.csv": row,
            "__MACOSX/master/CCCUSD_1440.csv": row,
            **{f"master/{name}USD_1440.csv": row for name in ("ETHPY", "XBTPY", "XRPRL", "XBTA")},
        },
    )
    later = _zip(
        tmp_path / "a-later.zip",
        {
            "AAAUSD_1440.csv": "1767139200,1.50,2.50,1.00,2.00,11.00,8\n"
            "1767225600,2.0,3.5,1.25,3.25,13.0,9\n"
            "1767312000,3.25,4.0,3.0,3.75,0,0\n"
        },
    )

    manifest = _daily([base, later], tmp_path / "data" / "daily-test")

    reader = ObservedReader(tmp_path / "data")
    bars = reader.read_series("daily-test", "bars.parquet")
    assert bars.schema == {
        "ts": pl.Datetime("us", "UTC"),
        "pair": pl.String,
        **dict.fromkeys(("open", "high", "low", "close", "volume"), pl.Float64),
    }
    assert bars.rows() == [
        (datetime(2025, 12, 30, tzinfo=UTC), "AAA", 1.0, 2.0, 0.5, 1.5, 10.0),
        (datetime(2025, 12, 31, tzinfo=UTC), "AAA", 1.5, 2.5, 1.0, 2.0, 11.0),
        (datetime(2025, 12, 31, tzinfo=UTC), "BBB", 20.0, 25.0, 15.0, 22.0, 3.0),
        (datetime(2026, 1, 1, tzinfo=UTC), "AAA", 2.0, 3.5, 1.25, 3.25, 13.0),
        (datetime(2026, 1, 2, tzinfo=UTC), "AAA", 3.25, 4.0, 3.0, 3.75, 0.0),
    ]
    assert reader.vouched_status() == {"daily-test": "checked (1 vouched hashes)"}
    assert json.loads((tmp_path / "data" / "daily-test" / "manifest.json").read_text()) == manifest
    assert manifest["written_at"] == _WRITTEN_AT
    assert manifest["provenance"] == {
        "source": "a made-up archive",
        "raw_sha256": {"z-base.zip": _sha256(base), "a-later.zip": _sha256(later)},
        "days_told_differently": {"AAA": 1},
    }


@pytest.mark.parametrize(
    "rows, reason",
    [
        (["1775001600,1.0,2.0,0.5,1.5,10.0,7"], "after 2026-03-31"),
        (["1767312060,1.0,2.0,0.5,1.5,10.0,7"], "off midnight"),
        (
            [
                "1767312000,1.0,2.0,0.5,0,10.0,7",
                "1767312000,1.0,2.0,0,1.5,10.0,7",
                "1767312000,1.0,-2.0,0.5,1.5,10.0,7",
                "1767312000,nan,2.0,0.5,1.5,10.0,7",
            ],
            "a price that is no number above 0",
        ),
        (["1767312000,1.0,2.0,0.5,1.5,,7", "1767312000,1.0,2.0,0.5,1.5,-1.0,7"], "a volume that is no number from 0 up"),
        (
            ["1767312000,1.0,0.5,2.0,1.5,10.0,7", "1767312000,1.0,1.4,0.5,1.5,10.0,7", "1767312000,1.0,2.0,1.1,1.5,10.0,7"],
            "a high or a low inside the open and the close",
        ),
        (["1767312000,1.0,x,0.5,1.5,10.0,7"], "could not parse `x`"),
        (["1767312000,1.0,2.0,0.5,1.5,7"], "a row without its seventh field"),
    ],
    ids=[
        "after the end",
        "off midnight",
        "a price of 0",
        "an empty volume",
        "a high under the close",
        "a letter for a price",
        "a short row",
    ],
)
def test_the_daily_set_refuses(tmp_path, rows, reason):
    for row in rows:
        entries = {"AAAUSD_1440.csv": f"1767225600,1.0,2.0,0.5,1.5,10.0,7\n{row}\n"}
        with pytest.raises(DerivativesError, match=rf"bad\.zip/AAAUSD_1440\.csv: .*{reason}"):
            _daily([_zip(tmp_path / "bad.zip", entries)], tmp_path / "out")
        assert not (tmp_path / "out").exists()


def test_archives_without_a_bar_of_a_usd_pair_are_refused(tmp_path):
    for entries in ({"AAAEUR_1440.csv": "1767225600,1.0,2.0,0.5,1.5,10.0,7\n"}, {"AAAUSD_1440.csv": ""}):
        with pytest.raises(DerivativesError, match=r"bad\.zip: no bar of a USD pair"):
            _daily([_zip(tmp_path / "bad.zip", entries)], tmp_path / "out")
        assert not (tmp_path / "out").exists()


def _stamp(hour):
    return _NEW_YEAR + hour * _HOUR


def _rate(contract, hour):
    return (hour + 1) * {_BTC: 1e-7, _CCC: -2e-7, _DDD: 5e-7}[contract]


def _candle(stamp, open_, close="1"):
    return {"time": int(stamp.timestamp() * 1000), "open": open_, "high": "900", "low": "1", "close": close, "volume": "0"}


def _raw():
    """The panel's raw content: two contracts listed for 90 and 10 days of 2026Q1, one without a USD pair, and one never listed,
    which stands in no file but the universe. The export is dark on 5 January, hours 96 to 119 of the year, and the service
    tells 4 and 5 January."""
    hours = {_CCC: 240, _BTC: 2160, _DDD: 2160}
    first_open = {_CCC: 500, _BTC: 100, _DDD: 700}
    return {
        "universe": {
            _CCC: {"base": "CCC", "open": "2022-03-01", "close": "2026-01-11", "spot_first": "2020-01-01", "alive_days": 1},
            _BTC: {"base": "BTC", "open": "2022-04-01", "close": None, "spot_first": "2019-01-01", "alive_days": 1},
            _DDD: {"base": "DDD", "open": "2022-02-01", "close": None, "spot_first": None, "alive_days": 1},
            _EEE: {"base": "DOGE", "open": "2022-05-01", "close": None, "spot_first": "2021-01-01", "alive_days": 1},
        },
        # A quarter before 2023Q4 is not read: its contract stands in no other file.
        "lists": {"2023Q3": ["PF_OLDUSD"], "2026Q1": [_CCC, _BTC]},
        "export": {c: [(_stamp(h), _rate(c, h)) for h in range(n) if not 96 <= h < 120] for c, n in hours.items()},
        "service": {c: {f"{_stamp(h):%Y-%m-%dT%H:%M:%SZ}": _rate(c, h) for h in range(72, 120)} for c in hours},
        "costs": {
            _CCC: {"1767225600": 1.25, "1767229200": None, "1767232800": 2},
            _BTC: {"1767225600": 0.5, "1774998000": 0.75},
            _DDD: {"1767225600": 9.0},
        },
        "marks": {
            c: [
                candle
                for day in range(n // 24)
                for candle in (
                    _candle(_stamp(24 * day), "800"),
                    _candle(_stamp(24 * day + 1), str(first_open[c] + day), close=str(first_open[c] + day + 0.5)),
                )
            ]
            for c, n in hours.items()
        },
    }


def _save(folder, raw):
    """`raw` written in the raw files' shapes; the freezer's file arguments."""
    (folder / "mark").mkdir(parents=True)
    for name in ("universe", "lists", "service", "costs"):
        (folder / f"{name}.json").write_text(json.dumps(raw[name]))
    for contract, candles in raw["marks"].items():
        (folder / "mark" / f"{contract}.json").write_text(json.dumps({"candles": candles}))
    header = "timestamp,tradeable,absolute_rate,relative_rate\n"
    entries = {
        f"exports/{contract}.csv": header
        + "".join(f"{stamp:%Y-%m-%d %H:%M:%S},{contract},0.5,{'' if rate is None else rate}\n" for stamp, rate in rates)
        for contract, rates in raw["export"].items()
    }
    other = {
        name: "not a funding file" for name in ("exports/PI_BTCUSD.csv", "exports/PV_BTCUSD.csv", f"__MACOSX/exports/._{_CCC}.csv")
    }
    files = {name: folder / f"{name}.json" for name in ("universe", "lists", "service", "costs")}
    return files | {"export": _zip(folder / "funding.zip", other | entries), "marks": folder / "mark"}


def _panel(files, out):
    return freeze_futures_panel(**files, out_root=out, written_at=_WRITTEN_AT, source="made-up answers")


def test_the_panel_holds_the_contracts_with_a_usd_pair_their_marks_costs_and_funding(tmp_path):
    raw = _raw()
    early = datetime(2023, 9, 29, 23, tzinfo=UTC)
    raw["export"][_BTC].insert(0, (early, 1e-5))
    raw["service"][_CCC][f"{early:%Y-%m-%dT%H:%M:%SZ}"] = 1e-5
    raw["marks"][_BTC].insert(0, _candle(datetime(2023, 9, 29, 1, tzinfo=UTC), "90"))
    raw["marks"][_BTC].append(raw["marks"][_BTC][-1])
    raw["costs"][_BTC]["1685491200"] = 3.0
    files = _save(tmp_path / "raw", raw)

    manifest = _panel(files, tmp_path / "data" / "panel-test")

    reader = ObservedReader(tmp_path / "data")
    frames = {name: reader.read_series("panel-test", f"{name}.parquet") for name in ("contracts", "marks", "costs", "funding")}
    ts = pl.Datetime("us", "UTC")
    assert frames["contracts"].schema == {
        "ts": ts,
        "contract": pl.String,
        "pair": pl.String,
        "opened": pl.Date,
        "closed": pl.Date,
    }
    assert frames["contracts"].rows() == [
        (_LAST_DAY, _BTC, "XBT", date(2022, 4, 1), None),
        (_LAST_DAY, _CCC, "CCC", date(2022, 3, 1), date(2026, 1, 11)),
        (_LAST_DAY, _EEE, "XDG", date(2022, 5, 1), None),
    ]
    assert frames["marks"].schema == {"ts": ts, "contract": pl.String, "mark": pl.Float64}
    assert frames["marks"].rows() == sorted(
        [(_stamp(24 * day + 1), _BTC, 100.0 + day) for day in range(90)]
        + [(_stamp(24 * day + 1), _CCC, 500.0 + day) for day in range(10)]
    )
    assert frames["costs"].schema == {"ts": ts, "contract": pl.String, "cost_bp": pl.Float64}
    assert frames["costs"].rows() == [
        (datetime(2023, 5, 31, tzinfo=UTC), _BTC, 3.0),
        (_stamp(0), _BTC, 0.5),
        (_stamp(0), _CCC, 1.25),
        (_stamp(2), _CCC, 2.0),
        (datetime(2026, 3, 31, 23, tzinfo=UTC), _BTC, 0.75),
    ]
    assert frames["funding"].schema == {"ts": ts, "contract": pl.String, "funding_rate": pl.Float64}
    assert frames["funding"].rows() == sorted(
        [(_stamp(h), _BTC, _rate(_BTC, h)) for h in range(2160)] + [(_stamp(h), _CCC, _rate(_CCC, h)) for h in range(240)]
    )
    assert reader.vouched_status() == {"panel-test": "checked (4 vouched hashes)"}
    assert json.loads((tmp_path / "data" / "panel-test" / "manifest.json").read_text()) == manifest
    read = [files[name] for name in ("universe", "lists", "export", "service", "costs")]
    read += [files["marks"] / f"{contract}.json" for contract in (_BTC, _CCC)]
    assert manifest["provenance"] == {
        "source": "made-up answers",
        "raw_sha256": {path.name: _sha256(path) for path in read},
        "funding": {"listed_hours": 2400, "listed_hours_held": 2400, "hours_both_hold": 48},
    }


def _add_export_row(stamp, rate):
    return lambda raw: raw["export"][_BTC].append((stamp, rate))


def _add_candle(stamp, open_):
    return lambda raw: raw["marks"][_BTC].append(_candle(stamp, open_))


def _reprice(open_):
    return lambda raw: raw["marks"][_BTC][3].update(open=open_)  # the candle of 01:00 on 2 January


def _set(name, contract, key, value):
    return lambda raw: raw[name][contract].__setitem__(key, value)


def _drop_48_hours(raw):
    raw["export"][_BTC] = [row for row in raw["export"][_BTC] if not _stamp(1000) <= row[0] < _stamp(1048)]


_APRIL = datetime(2026, 4, 1, tzinfo=UTC)


def _one_day_without_funding(raw):
    """`_CCC` listed for 24 of 4392 hours and told by neither source: 99 % of all listed hours are held still."""
    raw["universe"][_CCC]["close"] = "2026-01-02"
    raw["lists"]["2025Q4"] = [_BTC]
    raw["export"][_BTC] += [(_stamp(h), 1e-7) for h in range(-2208, 0)]
    del raw["export"][_CCC], raw["service"][_CCC]


_OFF_BY_1E_5 = _rate(_BTC, 80) * (1 + 1e-5)


@pytest.mark.parametrize(
    "changes",
    [
        [
            (_set("service", _BTC, "2026-04-01T00:00:00Z", 1e-5), r"service\.json: a row after 2026-03-31"),
            (_add_export_row(_APRIL, 1e-5), r"funding\.zip: a row after 2026-03-31"),
        ],
        [(_set("costs", _BTC, "1775001600", 1.0), r"costs\.json: a row after 2026-03-31")],
        [(_add_candle(_APRIL, "101"), "mark: a row after 2026-03-31")],
        [(_set("service", _BTC, "2026-01-04T08:00:00Z", _OFF_BY_1E_5), "the export and the service differ.* 2026-01-04 08:00:00")],
        [
            (_drop_48_hours, "2352 of 2400 listed hours"),
            (lambda raw: raw["lists"].update({"2023Q4": [_BTC]}), "2400 of 4608 listed hours"),
        ],
        [(_set("costs", _BTC, "1767227400", 1.0), r"costs\.json: a stamp off the hour")],
        [
            (_add_candle(_stamp(25), "102"), "mark: an hour told twice and differently"),
            (_add_export_row(_stamp(7), 1e-5), r"funding\.zip: an hour told twice and differently"),
        ],
        [(_reprice("0"), "mark: a price that is no number above 0")],
        [(_reprice("NaN"), "mark: a price that is no number above 0")],
        [
            (lambda raw: raw["marks"].pop(_CCC), "mark: no 01:00 price of the listed PF_CCCUSD"),
            (lambda raw: raw["marks"].clear(), "mark: no 01:00 price of the listed PF_BTCUSD"),
            (lambda raw: raw["universe"][_CCC].update(spot_first=None), "PF_CCCUSD is listed and has no USD pair"),
        ],
        [
            (_add_export_row(datetime(2026, 1, 5, 3, tzinfo=UTC), None), r"funding\.zip: a value that is no number"),
            (_set("service", _BTC, "2026-01-05T03:00:00Z", None), r"service\.json: a value that is no number"),
            (_set("costs", _BTC, "1767225600", float("nan")), r"costs\.json: a cost that is no number from 0 up"),
            (_set("costs", _BTC, "1767225600", -5.0), r"costs\.json: a cost that is no number from 0 up"),
        ],
        [(lambda raw: raw["lists"].pop("2026Q1"), r"lists\.json: no listed hour from 2023Q4 on")],
        [
            (lambda raw: raw["costs"].pop(_CCC), r"costs\.json: no cost of the listed PF_CCCUSD"),
            (lambda raw: raw["costs"].update({_BTC: {"1767225600": None}}), r"costs\.json: no cost of the listed PF_BTCUSD"),
            (lambda raw: raw["costs"].clear(), r"costs\.json: no cost of the listed PF_BTCUSD"),
        ],
        [
            (lambda raw: raw["marks"].update({_CCC: raw["marks"][_CCC][::2]}), "mark: no 01:00 price of the listed PF_CCCUSD"),
            (lambda raw: raw["marks"].update({_CCC: [], _BTC: []}), "mark: no 01:00 price of the listed PF_BTCUSD"),
        ],
        [(_one_day_without_funding, "funding: no hour of the listed PF_CCCUSD")],
    ],
    ids=[
        "funding after the end",
        "a cost after the end",
        "a mark after the end",
        "two rates 1e-5 apart",
        "under 99 %",
        "a cost off the hour",
        "an hour told twice",
        "a mark of 0",
        "a mark that is NaN",
        "a listed contract without its mark file",
        "a rate or a cost that is no number",
        "lists without a quarter from 2023Q4",
        "a listed contract without a cost",
        "a listed contract without a price at 01:00",
        "a listed contract without funding",
    ],
)
def test_the_panel_refuses(tmp_path, changes):
    for n, (change, reason) in enumerate(changes):
        raw = _raw()
        change(raw)
        with pytest.raises(DerivativesError, match=reason):
            _panel(_save(tmp_path / f"raw-{n}", raw), tmp_path / "out")
        assert not (tmp_path / "out").exists()


def test_a_difference_in_the_seventh_digit_is_rounding_and_the_exports_number_is_kept(tmp_path):
    raw = _raw()
    first = datetime(2023, 9, 30, tzinfo=UTC)  # the first hour the panel keeps
    raw["export"][_BTC].insert(0, (first, 3e-5))
    raw["service"][_BTC][f"{first:%Y-%m-%dT%H:%M:%SZ}"] = 3e-5 * (1 + 5e-8)

    manifest = _panel(_save(tmp_path / "raw", raw), tmp_path / "out")

    assert pl.read_parquet(tmp_path / "out" / "funding.parquet").row(0) == (first, _BTC, 3e-5)
    assert manifest["provenance"]["funding"] == {"listed_hours": 2400, "listed_hours_held": 2400, "hours_both_hold": 49}


def test_neither_writes_over_a_set_that_exists(tmp_path):
    archive = _zip(tmp_path / "base.zip", {"AAAUSD_1440.csv": "1767225600,1.0,2.0,0.5,1.5,10.0,7\n"})
    files = _save(tmp_path / "raw", _raw())
    out = tmp_path / "out"
    out.mkdir()
    for freeze in (lambda: _daily([archive], out), lambda: _panel(files, out)):
        with pytest.raises(DerivativesError, match="out exists; a frozen set is written once"):
            freeze()
        assert list(out.iterdir()) == []


def test_no_opening_day_shows_in_the_panels_span_or_a_files_stamps(tmp_path):
    raw = _raw()
    earlier = copy.deepcopy(raw)
    earlier["universe"][_CCC]["open"] = "2021-03-01"

    spans, stamps, opened = [], [], []
    for name, content in (("panel-a", raw), ("panel-b", earlier)):
        manifest = _panel(_save(tmp_path / f"raw-{name}", content), tmp_path / "data" / name)
        reader = ObservedReader(tmp_path / "data")
        frames = {relpath: reader.read_series(name, relpath) for relpath in manifest["series"]}
        spans.append(reader.block()[name]["span"])
        stamps.append({relpath: (leaf["first_ts"], leaf["last_ts"]) for relpath, leaf in manifest["series"].items()})
        opened.append(frames["contracts.parquet"]["opened"].to_list())

    btc, eee = date(2022, 4, 1), date(2022, 5, 1)
    assert opened == [[btc, date(2022, 3, 1), eee], [btc, date(2021, 3, 1), eee]]
    assert spans == [["2026-01-01 00:00:00+00:00", "2026-03-31 23:00:00+00:00"]] * 2
    assert stamps[0] == stamps[1]
