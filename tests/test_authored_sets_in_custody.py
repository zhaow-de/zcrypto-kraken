"""Each authored set this node holds has its custody copy: every file on the NAS's `hot/`, at its size and mtime."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from cli.config import CONFIG_FILENAME, load_config
from cli.data.sync import custody_gaps

pytestmark = pytest.mark.data

REPO = Path(__file__).resolve().parents[1]
CONFIG = load_config(REPO / CONFIG_FILENAME)
DATA = REPO / CONFIG.data_dir
HUB = CONFIG.nfs_mount_dir / "hot"


@pytest.mark.parametrize("set_name", CONFIG.data.authored_sets)
def test_every_file_of_an_authored_set_has_its_copy_on_the_hub(set_name):
    local = DATA / set_name
    if not local.is_dir():
        pytest.skip(f"{local} is absent: this node holds no copy of {set_name}")
    assert os.path.ismount(CONFIG.nfs_mount_dir), (
        f"the NAS is not mounted at {CONFIG.nfs_mount_dir}, so {set_name}'s custody copy cannot be read"
    )
    absent, differing = custody_gaps(local, HUB / set_name)
    assert not absent and not differing, (
        f"{set_name} is not whole in custody ({HUB / set_name}):\n"
        + "".join(f"  absent: {rel}\n" for rel in absent)
        + "".join(f"  differs: {rel}\n" for rel in differing)
        + "an absent file: run `uv run zcrypto data push` from the main checkout. A differing file was changed after "
        "its push, and the hub keeps the first copy of a path: write the change under a new name and push that."
    )
