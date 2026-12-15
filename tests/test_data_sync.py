import hashlib
import json
import os
import re
import subprocess
from datetime import date
from pathlib import Path

import pytest

from cli.data.errors import DataSyncError
from cli.data.sync import HELD, custody_gaps, fetch_hot, logger, push_hot
from tests.logcapture import messages_of
from tests.rolling_fixtures import line_bytes, write_chain

_ROLLING = "ohlc-rolling"


def _mk(root: Path, rel: str, content: bytes) -> Path:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(content)
    return p


def test_fetch_is_additive_and_idempotent(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    _mk(hot, "ohlc-full/BTC/EUR/1440.parquet", b"remote")
    r1 = fetch_hot(hot, data, verify=False)
    assert r1.new_files == ("ohlc-full/BTC/EUR/1440.parquet",)
    r2 = fetch_hot(hot, data, verify=False)
    assert r2.new_files == () and r2.skipped_existing == 1


def test_fetch_never_overwrites_a_changed_file(tmp_path):
    # spec 00056 D1c: rsync `--ignore-existing` makes a changed remote file untransmittable by construction.
    hot, data = tmp_path / "hot", tmp_path / "data"
    _mk(hot, "ohlc-full/x.parquet", b"remote-v2")
    local = _mk(data, "ohlc-full/x.parquet", b"local-v1")
    fetch_hot(hot, data, verify=False)
    assert local.read_bytes() == b"local-v1"


def test_fetch_missing_hot_dir_raises(tmp_path):
    with pytest.raises(DataSyncError, match="hot"):
        fetch_hot(tmp_path / "absent", tmp_path / "data", verify=False)


def test_push_only_allowlisted_sets_and_additive(tmp_path):
    # Non-parquet payloads on purpose: this pins WHICH SETS travel; a parquet would also engage the
    # attestation check and conflate the two.
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "ohlc-full/a.json", b"A")
    _mk(data, "engine-store/secret.parquet", b"NO")
    dest.mkdir()
    push_hot(data, ["ohlc-full"], str(dest) + "/")
    assert (dest / "ohlc-full/a.json").read_bytes() == b"A"
    assert not (dest / "engine-store").exists()


def test_push_refuses_missing_authored_set(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "dest").mkdir()
    with pytest.raises(DataSyncError, match="universe"):
        push_hot(tmp_path / "data", ["universe"], str(tmp_path / "dest") + "/")


def test_push_refuses_a_held_set_before_any_rsync(tmp_path):
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "snapshots/s.json", b"S")
    _mk(data, "rung3/2026-12-21T00Z/balance.json", b"provisional")
    _mk(data, f"rung3/{HELD}", b"rung 3 entry 2026-12-21T00Z\n")
    dest.mkdir()
    calls = []
    with pytest.raises(DataSyncError, match=r"rung3 is held \(rung 3 entry 2026-12-21T00Z\)"):
        push_hot(data, ["snapshots", "rung3"], str(dest) + "/", runner=lambda *a, **k: calls.append(a))
    assert calls == []


def test_a_hold_refuses_a_push_of_another_set_too(tmp_path):
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "snapshots/s.json", b"S")
    _mk(data, f"rung3/{HELD}", b"rung 3 entry 2026-12-21T00Z\n")
    dest.mkdir()
    calls = []
    with pytest.raises(DataSyncError, match="rung3 is held"):
        push_hot(data, ["snapshots", "rung3"], str(dest) + "/", only=["snapshots"], runner=lambda *a, **k: calls.append(a))
    assert calls == []


def test_a_push_of_named_sets_sends_those_alone(tmp_path):
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "snapshots/s.json", b"S")
    _mk(data, "rung3/w/r.json", b"R")
    dest.mkdir()
    report = push_hot(data, ["snapshots", "rung3"], str(dest) + "/", only=["snapshots"])
    assert report.new_files == ("snapshots/s.json",)
    assert not (dest / "rung3").exists()


def test_a_named_set_outside_the_authored_sets_is_refused_before_any_rsync(tmp_path):
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "engine-store/x.json", b"NO")
    dest.mkdir()
    calls = []
    with pytest.raises(DataSyncError, match="engine-store is not an authored set"):
        push_hot(data, ["snapshots"], str(dest) + "/", only=["engine-store"], runner=lambda *a, **k: calls.append(a))
    assert calls == []


def test_push_never_overwrites_dest(tmp_path):
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "snapshots/s.json", b"local-new")
    kept = _mk(dest, "snapshots/s.json", b"dest-old")
    push_hot(data, ["snapshots"], str(dest) + "/")
    assert kept.read_bytes() == b"dest-old"


def test_push_extra_sets_pushes_minted_siblings(tmp_path):
    # Non-parquet payload for the same reason as the allowlist test above.
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "ohlc-full-20260718/a.json", b"A")
    dest.mkdir()
    push_hot(data, [], str(dest) + "/", extra_sets=["ohlc-full-20260718"])
    assert (dest / "ohlc-full-20260718/a.json").read_bytes() == b"A"


def test_push_refuses_a_parquet_set_attested_by_nothing(tmp_path):
    # Push has no --no-verify counterpart: the hub never overwrites, so unattested bytes that leave
    # are final on every node.
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "ohlc-full/a.parquet", b"A")
    dest.mkdir()
    with pytest.raises(DataSyncError, match="never overwrites"):
        push_hot(data, ["ohlc-full"], str(dest) + "/")
    assert not list(dest.rglob("*.parquet")), "refused after the bytes had already left"


def test_a_stamped_set_is_published_via_extra_sets_beside_the_legacy_one(tmp_path):
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "universe-20260811/point-in-time-universe.json", b"new")
    kept = _mk(dest, "universe/point-in-time-universe.json", b"legacy")
    report = push_hot(data, [], str(dest) + "/", extra_sets=["universe-20260811"])
    assert report.new_files == ("universe-20260811/point-in-time-universe.json",)
    assert kept.read_bytes() == b"legacy"


def test_publishing_the_same_stamp_twice_creates_nothing_the_second_time(tmp_path):
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "universe-20260811/point-in-time-universe.json", b"v1")
    dest.mkdir()
    push_hot(data, [], str(dest) + "/", extra_sets=["universe-20260811"])
    report = push_hot(data, [], str(dest) + "/", extra_sets=["universe-20260811"])
    assert report.new_files == () and report.skipped_existing == 1


def test_a_new_stamp_never_modifies_a_previously_published_one(tmp_path):
    data, dest = tmp_path / "data", tmp_path / "dest"
    _mk(data, "universe-20260811/point-in-time-universe.json", b"v1")
    dest.mkdir()
    push_hot(data, [], str(dest) + "/", extra_sets=["universe-20260811"])
    _mk(data, "universe-20260812/point-in-time-universe.json", b"v2")
    report = push_hot(data, [], str(dest) + "/", extra_sets=["universe-20260812"])
    assert report.new_files and all(n.startswith("universe-20260812/") for n in report.new_files)
    assert (dest / "universe-20260811" / "point-in-time-universe.json").read_bytes() == b"v1"


def test_fetch_verifies_manifest_and_fails_on_corruption(tmp_path):
    import json

    import polars as pl

    from cli.ohlc.dataset import dataset_hash

    hot, data = tmp_path / "hot", tmp_path / "data"
    # The real hot-set manifest shape: series[symbol][grid] = {sha256, ...}, parquet at <symbol>/<grid>.parquet.
    good = pl.DataFrame({"ts": [1, 2], "close": [1.0, 2.0]})
    f = hot / "ohlc-test/BTC/EUR/1440.parquet"
    f.parent.mkdir(parents=True)
    good.write_parquet(f)
    (hot / "ohlc-test/manifest.json").write_text(
        json.dumps({"series": {"BTC/EUR": {"1440": {"rows": 2, "sha256": dataset_hash(good)}}}})
    )
    r = fetch_hot(hot, data)  # verify=True is the default
    assert "ohlc-test/BTC/EUR/1440.parquet" in r.new_files

    bad = hot / "ohlc-bad/BTC/EUR/1440.parquet"
    bad.parent.mkdir(parents=True)
    pl.DataFrame({"ts": [9]}).write_parquet(bad)
    (hot / "ohlc-bad/manifest.json").write_text(json.dumps({"series": {"BTC/EUR": {"1440": {"sha256": "0" * 64}}}}))
    with pytest.raises(DataSyncError, match="content hash"):
        fetch_hot(hot, data)


def test_fetch_verifies_flat_funding_shape_manifest(tmp_path):
    import json

    import polars as pl

    from cli.ohlc.dataset import dataset_hash

    hot, data = tmp_path / "hot", tmp_path / "data"
    good = pl.DataFrame({"ts": [1, 2], "rate": [0.01, 0.02]})
    f = hot / "derivatives-funding/BTCUSDT/funding.parquet"
    f.parent.mkdir(parents=True)
    good.write_parquet(f)
    (hot / "derivatives-funding/manifest.json").write_text(
        json.dumps({"series": {"BTCUSDT": {"rows": 2, "sha256": dataset_hash(good)}}})
    )
    r = fetch_hot(hot, data)
    assert "derivatives-funding/BTCUSDT/funding.parquet" in r.new_files


def test_fetch_refuses_a_parquet_set_whose_manifest_vouches_nothing(tmp_path):
    # Holdout-style manifest: a manifest-level manifest_sha256 and no per-parquet sha256.
    import json

    import polars as pl

    hot, data = tmp_path / "hot", tmp_path / "data"
    f = hot / "ohlc-holdout/ADA/1440.parquet"
    f.parent.mkdir(parents=True)
    pl.DataFrame({"ts": [1]}).write_parquet(f)
    (hot / "ohlc-holdout/manifest.json").write_text(json.dumps({"series": {"ADA": {"rows": 1}}, "manifest_sha256": "a" * 64}))
    with pytest.raises(DataSyncError, match="ships parquet but is attested by neither"):
        fetch_hot(hot, data)
    # Against a FRESH destination: a fetch verifies after rsync, so the refused bytes are already
    # on disk in `data`.
    r = fetch_hot(hot, tmp_path / "data2", verify=False)
    assert "ohlc-holdout/ADA/1440.parquet" in r.new_files


def test_fetch_refuses_a_parquet_set_with_no_manifest_at_all(tmp_path):
    import polars as pl

    hot, data = tmp_path / "hot", tmp_path / "data"
    f = hot / "universe/u.parquet"
    f.parent.mkdir(parents=True)
    pl.DataFrame({"x": [1]}).write_parquet(f)
    with pytest.raises(DataSyncError, match="ships parquet but is attested by neither"):
        fetch_hot(hot, data)


def test_fetch_ignores_a_set_that_ships_no_parquet(tmp_path):
    # universe/ and snapshots/ ship JSON and never enter the parquet loop; fail-closed must not
    # touch them, or every fetch breaks.
    hot, data = tmp_path / "hot", tmp_path / "data"
    f = hot / "universe/selection.json"
    f.parent.mkdir(parents=True)
    f.write_text("{}")
    r = fetch_hot(hot, data)
    assert "universe/selection.json" in r.new_files


def _flip(path: Path) -> None:
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 0xFF
    path.write_bytes(bytes(data))


def _pending(lines: list[str], relpath: str) -> bool:
    return any(f"{_ROLLING}/{relpath}" in line and "pending" in line for line in lines)


def test_fetch_admits_a_rolling_day_file_matching_its_line(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    write_chain(hot / _ROLLING)
    report = fetch_hot(hot, data)
    assert {f"{_ROLLING}/days/BTC/EUR/2026/10/03.parquet", f"{_ROLLING}/index/2026/10/03.json"} <= set(report.new_files)


def test_fetch_refuses_a_rolling_day_file_disagreeing_with_its_line(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    write_chain(hot / _ROLLING)
    _flip(hot / _ROLLING / "days/BTC/EUR/2026/10/02.parquet")
    with pytest.raises(DataSyncError, match=f"{_ROLLING}/days/BTC/EUR/2026/10/02.parquet hashes to"):
        fetch_hot(hot, data)


def test_fetch_leaves_a_rolling_day_file_no_line_names_pending(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    (hot / _ROLLING / write_chain(hot / _ROLLING)[-1]).unlink()
    with messages_of(logger) as lines:
        report = fetch_hot(hot, data)
    assert f"{_ROLLING}/days/BTC/EUR/2026/10/03.parquet" in report.new_files
    assert _pending(lines, "days/BTC/EUR/2026/10/03.parquet"), lines


def test_fetch_refuses_a_fetched_chain_whose_link_is_broken(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    second = hot / _ROLLING / write_chain(hot / _ROLLING, days=2)[2]
    line = json.loads(second.read_bytes())
    line["prev"] = hashlib.sha256(b"another line").hexdigest()
    second.write_bytes(line_bytes(line))
    with pytest.raises(DataSyncError, match="index/2026/10/02.json: its prev is not the sha256 of index/2026/10/01.json"):
        fetch_hot(hot, data)


def test_fetch_compares_a_pending_file_when_its_line_arrives(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    newest = hot / _ROLLING / write_chain(hot / _ROLLING)[-1]
    line = newest.read_bytes()
    newest.unlink()
    fetch_hot(hot, data)
    _flip(data / _ROLLING / "days/BTC/EUR/2026/10/03.parquet")
    newest.write_bytes(line)
    with pytest.raises(DataSyncError, match=f"{_ROLLING}/days/BTC/EUR/2026/10/03.parquet hashes to"):
        fetch_hot(hot, data)


def _a_line_ahead_of_its_file(hot: Path) -> tuple[Path, bytes]:
    write_chain(hot / _ROLLING)
    late = hot / _ROLLING / "days/ETH/BTC/2026/10/03.parquet"
    held = late.read_bytes()
    late.unlink()
    return late, held


def test_fetch_admits_a_line_ahead_of_its_file_as_pending(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    late, held = _a_line_ahead_of_its_file(hot)
    with messages_of(logger) as lines:
        first = fetch_hot(hot, data)
    assert f"{_ROLLING}/index/2026/10/03.json" in first.new_files
    assert _pending(lines, "days/ETH/BTC/2026/10/03.parquet"), lines
    late.write_bytes(held)
    assert fetch_hot(hot, data).new_files == (f"{_ROLLING}/days/ETH/BTC/2026/10/03.parquet",)


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses directory permissions")
def test_fetch_refuses_a_hub_index_it_cannot_list_in_one_line(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    write_chain(hot / _ROLLING)
    month = hot / _ROLLING / "index/2026/10"

    # rsync refuses a directory it cannot list as well, so the month is hidden once the transfer is done: a hub read
    # failing between the copy and its verification.
    def rsync_then_hide(argv, **kwargs):
        result = subprocess.run(argv, **kwargs)
        os.chmod(month, 0o000)
        return result

    try:
        with pytest.raises(DataSyncError, match=rf"^data fetch: {_ROLLING}: .*Permission denied: '{re.escape(str(month))}'$"):
            fetch_hot(hot, data, runner=rsync_then_hide)
    finally:
        os.chmod(month, 0o755)


@pytest.mark.skipif(os.geteuid() == 0, reason="root bypasses directory permissions")
def test_fetch_refuses_a_listed_file_under_a_directory_it_cannot_search_never_reads_it_as_pending(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    # BTC/EUR's files arrived before their lines and the newest line names none of them, so the trailing head never
    # stats their directory: only the new lines' own check reaches it.
    write_chain(hot / _ROLLING, holes={date(2026, 10, 3): {"BTC/EUR"}})
    for day in ("01", "02"):
        rel = f"{_ROLLING}/days/BTC/EUR/2026/10/{day}.parquet"
        _mk(data, rel, (hot / rel).read_bytes())
    month = data / _ROLLING / "days/BTC/EUR/2026/10"

    def rsync_then_hide(argv, **kwargs):
        result = subprocess.run(argv, **kwargs)
        os.chmod(month, 0o000)
        return result

    first = re.escape(str(month / "01.parquet"))
    try:
        with pytest.raises(DataSyncError, match=rf"^data fetch: {_ROLLING}: .*Permission denied: '{first}'$"):
            fetch_hot(hot, data, runner=rsync_then_hide)
    finally:
        os.chmod(month, 0o755)


def test_fetch_refuses_a_file_arriving_after_its_line_whose_bytes_disagree(tmp_path):
    hot, data = tmp_path / "hot", tmp_path / "data"
    late, held = _a_line_ahead_of_its_file(hot)
    fetch_hot(hot, data)
    late.write_bytes(held)
    _flip(late)
    with pytest.raises(DataSyncError, match=f"{_ROLLING}/days/ETH/BTC/2026/10/03.parquet hashes to"):
        fetch_hot(hot, data)


def _copied(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(src.read_bytes())
    st = src.stat()
    os.utime(dst, ns=(st.st_atime_ns, st.st_mtime_ns))


def test_a_set_whose_every_file_reached_the_hub_has_no_custody_gap(tmp_path):
    local, hub = tmp_path / "data" / "rung3", tmp_path / "hot" / "rung3"
    for rel in ("2026-12-08T20Z/balance.json", "weekly/2026-W50/ledgers.csv"):
        _copied(_mk(local, rel, b"row\n"), hub / rel)
    _mk(hub, "weekly/2026-W51/ledgers.csv", b"another node's\n")
    assert custody_gaps(local, hub) == ((), ())


def test_a_file_the_hub_lacks_is_named_absent(tmp_path):
    local, hub = tmp_path / "data" / "rung3", tmp_path / "hot" / "rung3"
    _copied(_mk(local, "weekly/2026-W50/ledgers.csv", b"row\n"), hub / "weekly/2026-W50/ledgers.csv")
    _mk(local, "weekly/2026-W51/ledgers.csv", b"row\n")
    assert custody_gaps(local, hub) == (("weekly/2026-W51/ledgers.csv",), ())


def test_a_file_the_hub_lacks_is_owed_only_once_written_before_the_cut(tmp_path):
    local, hub = tmp_path / "data" / "rung3", tmp_path / "hot" / "rung3"
    os.utime(_mk(local, "2026-12-08T20Z/balance.json", b"row\n"), (1_000, 1_000))
    _mk(local, "2026-12-15T04Z/balance.json", b"row\n")
    assert custody_gaps(local, hub, owed_before=2_000) == (("2026-12-08T20Z/balance.json",), ())


def test_a_sets_hold_is_no_custody_gap(tmp_path):
    local, hub = tmp_path / "data" / "rung3", tmp_path / "hot" / "rung3"
    os.utime(_mk(local, HELD, b"rung 3 entry 2026-12-21T00Z\n"), (1_000, 1_000))
    hub.mkdir(parents=True)
    assert custody_gaps(local, hub) == ((), ())


def test_a_differing_file_is_named_whenever_it_was_written(tmp_path):
    local, hub = tmp_path / "data" / "rung3", tmp_path / "hot" / "rung3"
    sized = _mk(local, "a/balance.json", b"v1\n")
    _copied(sized, hub / "a/balance.json")
    sized.write_bytes(b"v2, longer\n")
    assert custody_gaps(local, hub, owed_before=0) == ((), ("a/balance.json",))


def test_a_file_rewritten_after_its_push_is_named_differing(tmp_path):
    local, hub = tmp_path / "data" / "rung3", tmp_path / "hot" / "rung3"
    sized = _mk(local, "a/balance.json", b"v1\n")
    _copied(sized, hub / "a/balance.json")
    st = sized.stat()
    sized.write_bytes(b"v2, longer\n")
    os.utime(sized, ns=(st.st_atime_ns, st.st_mtime_ns))
    rewritten = _mk(local, "b/balance.json", b"same\n")
    _copied(rewritten, hub / "b/balance.json")
    st = rewritten.stat()
    rewritten.write_bytes(b"sAme\n")
    os.utime(rewritten, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))
    assert custody_gaps(local, hub) == ((), ("a/balance.json", "b/balance.json"))


def test_a_copy_whose_mtime_alone_moved_is_no_gap(tmp_path):
    local, hub = tmp_path / "data" / "ohlc-full", tmp_path / "hot" / "ohlc-full"
    manifest = _mk(local, "manifest.json", b"{}\n")
    _copied(manifest, hub / "manifest.json")
    st = manifest.stat()
    os.utime(manifest, ns=(st.st_atime_ns, st.st_mtime_ns + 2_100_000_000_000))
    assert custody_gaps(local, hub) == ((), ())
