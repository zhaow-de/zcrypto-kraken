"""Each authored set this node holds has its custody copy on `hot/`: every file a day old, with its bytes."""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from cli.config import CONFIG_FILENAME, load_config
from cli.data.sync import HELD, custody_gaps
from tests.skip_gates import nothing_found_under

pytestmark = pytest.mark.data

REPO = Path(__file__).resolve().parents[1]
CONFIG = load_config(REPO / CONFIG_FILENAME)
DATA = REPO / "data"
HUB = CONFIG.nfs_mount_dir / "hot"
# A re-birth's push waits past its birth's boundary, hours after its export wrote the directory.
OWED_AFTER_S = 24 * 60 * 60


@pytest.mark.parametrize("set_name", CONFIG.data.authored_sets)
def test_every_file_of_an_authored_set_has_its_copy_on_the_hub(set_name):
    if nothing_found_under(DATA, set_name):
        pytest.skip(f"data/{set_name} is absent in this checkout")
    local = DATA / set_name
    assert os.path.ismount(CONFIG.nfs_mount_dir), (
        f"the NAS is not mounted at {CONFIG.nfs_mount_dir}, so {set_name}'s custody copy cannot be read"
    )
    absent, differing = custody_gaps(local, HUB / set_name, owed_before=time.time() - OWED_AFTER_S)
    held = local / HELD
    assert not absent and not differing, (
        f"{set_name} is not whole in custody ({HUB / set_name}):\n"
        + "".join(f"  absent: {rel}\n" for rel in absent)
        + "".join(f"  differs: {rel}\n" for rel in differing)
        + (f"  held: {held.read_text(errors='replace').strip()}\n" if held.is_file() else "")
        + f"an absent file was written over a day ago: once the procedure that wrote it has finished, run "
        f"`uv run zcrypto data push --set {set_name}` from the main checkout, which a hold refuses until the procedure "
        "it names takes it off; a rung-3 `<stamp>.aside-*` is its sitting's to delete, or its overrun step's to rename, "
        "not to push under its own name. A differing file was changed after its push, and the hub keeps the first copy "
        "of a path: write the change under a new name and push that."
    )
