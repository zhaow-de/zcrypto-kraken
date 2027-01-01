"""The part of the suite one CI machine runs: `--shard K/N` (`tests/conftest.py`) keeps the cases whose part is K.

A case's part follows from its node id and N alone, never from what else was collected, so each case the N machines
collect runs on exactly one of them."""

from __future__ import annotations

import argparse
import zlib


def parse_shard(value: str) -> tuple[int, int]:
    part, _, count = value.partition("/")
    if not (part.isdecimal() and count.isdecimal() and 1 <= int(part) <= int(count)):
        raise argparse.ArgumentTypeError(f"{value!r} is not K/N with 1 <= K <= N")
    return int(part), int(count)


def shard_of(nodeid: str, count: int) -> int:
    """The part, 1 to `count`. A checksum, not `hash()`, which each process salts differently."""
    return zlib.crc32(nodeid.encode()) % count + 1
