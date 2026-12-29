"""The one door: a restored row read by `_read_id` and answered by the venue's report alone, its matrix, and every read
of a row's txid or its cache copy going through it.

Its tests reach `cli/config.py`, `cli/engine/journal.py`, `cli/engine/node.py` and `cli/engine/venue.py` through
`tests/engine_executor_builders.py` and the doubles of `tests/test_engine_executor.py`; each is named here so
`infra/scripts/consumers.sh --direct` maps it to this file."""

from __future__ import annotations

import ast
import logging
from datetime import timedelta
from pathlib import Path

import pytest
from nautilus_trader.model import OrderCanceled, OrderStatus, VenueOrderId
from test_engine_executor import NOW, StubCache, StubClient, _resting_limit_order, _VenueCancel, _VenueFills, _VenueOrders

import cli.engine.executor as executor_module
from cli.engine.execgate import GateLevel
from cli.engine.execledger import update_submitted_row
from cli.engine.instruments import INSTRUMENT_IDS
from tests.engine_executor_builders import (
    _EXTERNAL,
    _NO_TXID,
    _OTHER_TXID,
    _TXID,
    _boundary,
    _cache_config,
    _deliver_external_event,
    _event,
    _executor,
    _executor_errors,
    _fill,
    _fill_report,
    _gate,
    _intent_entry,
    _kill_file,
    _pending_plan_entry,
    _reconnect,
    _record,
    _report,
    _restored_order,
    _submitted_row,
    _unaccepted_order,
)

_ANCHOR_TXID = "OANCHR-ORDER-000001"

# ledger, txid, read, pass -> outcome, state, filled_qty, the mark's level, the intent; the case below builds each label.
_ONE_DOOR_MATRIX = [
    ("open", "recorded", "answers", "startup", "applied", "accepted", 0.0006, None, "pending"),
    ("open", "recorded", "omits", "startup", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "recorded", "fails", "startup", "unread", "accepted", 0.0004, None, "pending"),
    ("open", "copys", "answers", "startup", "applied", "accepted", 0.0006, None, "pending"),
    ("open", "copys", "omits", "startup", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "copys", "fails", "startup", "unread", "accepted", 0.0004, None, "pending"),
    ("open", "none", "omits", "startup", "marked", "ambiguous", 0.0004, "WARNING", "pending"),
    ("open", "none", "fails", "startup", "marked", "ambiguous", 0.0004, "WARNING", "pending"),
    ("open", "two", "answers", "startup", "applied", "accepted", 0.0006, None, "pending"),
    ("open", "two", "omits", "startup", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "two", "fails", "startup", "unread", "accepted", 0.0004, None, "pending"),
    ("open", "differs", "answers", "startup", "applied", "accepted", 0.0006, None, "pending"),
    ("open", "differs", "omits", "startup", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "differs", "fails", "startup", "unread", "accepted", 0.0004, None, "pending"),
    ("finished", "recorded", "answers", "startup", "applied", "filled", 0.001, None, "pending"),
    ("finished", "recorded", "omits", "startup", "marked", "filled", 0.001, "WARNING", "pending"),
    ("finished", "recorded", "fails", "startup", "unread", "filled", 0.001, None, "pending"),
    ("finished", "copys", "answers", "startup", "applied", "filled", 0.001, None, "pending"),
    ("finished", "copys", "omits", "startup", "marked", "filled", 0.001, "WARNING", "pending"),
    ("finished", "copys", "fails", "startup", "unread", "filled", 0.001, None, "pending"),
    ("finished", "none", "omits", "startup", "marked", "filled", 0.001, "WARNING", "pending"),
    ("finished", "none", "fails", "startup", "marked", "filled", 0.001, "WARNING", "pending"),
    ("finished", "two", "answers", "startup", "applied", "filled", 0.001, None, "pending"),
    ("finished", "two", "omits", "startup", "marked", "filled", 0.001, "WARNING", "pending"),
    ("finished", "two", "fails", "startup", "unread", "filled", 0.001, None, "pending"),
    ("finished", "differs", "answers", "startup", "applied", "filled", 0.001, None, "pending"),
    ("finished", "differs", "omits", "startup", "marked", "filled", 0.001, "WARNING", "pending"),
    ("finished", "differs", "fails", "startup", "unread", "filled", 0.001, None, "pending"),
    ("open", "recorded", "answers", "re-read", "applied", "accepted", 0.0006, None, "pending"),
    ("open", "recorded", "omits", "re-read", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "recorded", "fails", "re-read", "unread", "accepted", 0.0004, None, "pending"),
    ("open", "copys", "answers", "re-read", "recancelled", "canceled", 0.0006, None, "revoked"),
    ("open", "copys", "omits", "re-read", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "copys", "fails", "re-read", "unread", "ambiguous", 0.0004, None, "pending"),
    ("open", "two", "answers", "re-read", "applied", "accepted", 0.0006, None, "pending"),
    ("open", "two", "omits", "re-read", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "two", "fails", "re-read", "unread", "accepted", 0.0004, None, "pending"),
    ("open", "differs", "answers", "re-read", "recancelled", "canceled", 0.0006, None, "revoked"),
    ("open", "differs", "omits", "re-read", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "differs", "fails", "re-read", "unread", "ambiguous", 0.0004, None, "pending"),
    ("finished", "recorded", "answers", "re-read", "applied", "canceled", 0.0006, None, "revoked"),
    ("finished", "recorded", "omits", "re-read", "marked", "canceled", 0.0004, "WARNING", "pending"),
    ("finished", "recorded", "fails", "re-read", "unread", "canceled", 0.0004, None, "pending"),
    ("finished", "two", "answers", "re-read", "applied", "canceled", 0.0006, None, "revoked"),
    ("finished", "two", "omits", "re-read", "marked", "canceled", 0.0004, "WARNING", "pending"),
    ("finished", "two", "fails", "re-read", "unread", "canceled", 0.0004, None, "pending"),
    ("finished", "recorded", "answers", "restart", "applied", "canceled", 0.0006, None, "revoked"),
    ("finished", "recorded", "omits", "restart", "marked", "canceled", 0.0, "WARNING", "pending"),
    ("finished", "recorded", "fails", "restart", "unread", "canceled", 0.0, None, "pending"),
    ("finished", "two", "answers", "restart", "applied", "canceled", 0.0006, None, "revoked"),
    ("finished", "two", "omits", "restart", "marked", "canceled", 0.0, "WARNING", "pending"),
    ("finished", "two", "fails", "restart", "unread", "canceled", 0.0, None, "pending"),
    ("open", "recorded", "fails", "ledger-fails", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "fails", "ledger-fails", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "none", "fails", "ledger-fails", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "two", "fails", "ledger-fails", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "fails", "ledger-fails", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "answers", "early-terminal", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "recorded", "omits", "early-terminal", "marked", "canceled", 0.0004, "WARNING", "pending"),
    ("open", "recorded", "fails", "early-terminal", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "answers", "early-terminal", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "copys", "omits", "early-terminal", "marked", "canceled", 0.0004, "WARNING", "pending"),
    ("open", "copys", "fails", "early-terminal", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "none", "omits", "early-terminal", "marked", "canceled", 0.0004, "WARNING", "pending"),
    ("open", "none", "fails", "early-terminal", "marked", "canceled", 0.0004, "WARNING", "pending"),
    ("open", "two", "answers", "early-terminal", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "two", "omits", "early-terminal", "marked", "canceled", 0.0004, "WARNING", "pending"),
    ("open", "two", "fails", "early-terminal", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "answers", "early-terminal", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "differs", "omits", "early-terminal", "marked", "canceled", 0.0004, "WARNING", "pending"),
    ("open", "differs", "fails", "early-terminal", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "answers", "fill-after-answer", "applied", "canceled", 0.0006, None, "pending"),
    ("open", "copys", "answers", "fill-after-answer", "applied", "canceled", 0.0006, None, "pending"),
    ("open", "two", "answers", "fill-after-answer", "applied", "canceled", 0.0006, None, "pending"),
    ("open", "differs", "answers", "fill-after-answer", "applied", "canceled", 0.0006, None, "pending"),
    ("open", "recorded", "below-short", "startup", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "recorded", "below-unread", "startup", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "recorded", "below-covered", "startup", "covered", "accepted", 0.0004, None, "pending"),
    ("open", "copys", "below-short", "startup", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "copys", "below-unread", "startup", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "copys", "below-covered", "startup", "covered", "accepted", 0.0004, None, "pending"),
    ("open", "two", "below-short", "startup", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "two", "below-unread", "startup", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "two", "below-covered", "startup", "covered", "accepted", 0.0004, None, "pending"),
    ("open", "differs", "below-short", "startup", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "differs", "below-unread", "startup", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "differs", "below-covered", "startup", "covered", "accepted", 0.0004, None, "pending"),
    ("finished", "recorded", "below-unread", "startup", "refuted", "filled", 0.001, None, "pending"),
    ("finished", "recorded", "below-covered", "startup", "covered", "filled", 0.001, None, "filled"),
    ("finished", "copys", "below-unread", "startup", "refuted", "filled", 0.001, None, "pending"),
    ("finished", "copys", "below-covered", "startup", "covered", "filled", 0.001, None, "filled"),
    ("finished", "two", "below-unread", "startup", "refuted", "filled", 0.001, None, "pending"),
    ("finished", "two", "below-covered", "startup", "covered", "filled", 0.001, None, "filled"),
    ("finished", "differs", "below-unread", "startup", "refuted", "filled", 0.001, None, "pending"),
    ("finished", "differs", "below-covered", "startup", "covered", "filled", 0.001, None, "filled"),
    ("open", "recorded", "below-short", "re-read", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "recorded", "below-unread", "re-read", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "recorded", "below-covered", "re-read", "covered", "accepted", 0.0004, None, "pending"),
    ("open", "copys", "below-short", "re-read", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "below-unread", "re-read", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "below-covered", "re-read", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "two", "below-short", "re-read", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "two", "below-unread", "re-read", "refuted", "accepted", 0.0004, None, "pending"),
    ("open", "two", "below-covered", "re-read", "covered", "accepted", 0.0004, None, "pending"),
    ("open", "differs", "below-short", "re-read", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "below-unread", "re-read", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "below-covered", "re-read", "covered", "canceled", 0.0004, None, "revoked"),
    ("finished", "recorded", "below-short", "re-read", "refuted", "canceled", 0.0004, None, "pending"),
    ("finished", "recorded", "below-unread", "re-read", "refuted", "canceled", 0.0004, None, "pending"),
    ("finished", "recorded", "below-covered", "re-read", "covered", "canceled", 0.0004, None, "revoked"),
    ("finished", "two", "below-short", "re-read", "refuted", "canceled", 0.0004, None, "pending"),
    ("finished", "two", "below-unread", "re-read", "refuted", "canceled", 0.0004, None, "pending"),
    ("finished", "two", "below-covered", "re-read", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "recorded", "below-short", "early-terminal", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-unread", "early-terminal", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-covered", "early-terminal", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "copys", "below-short", "early-terminal", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "below-unread", "early-terminal", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "below-covered", "early-terminal", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "two", "below-short", "early-terminal", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "two", "below-unread", "early-terminal", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "two", "below-covered", "early-terminal", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "differs", "below-short", "early-terminal", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "below-unread", "early-terminal", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "below-covered", "early-terminal", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "recorded", "answers", "minted-before", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "recorded", "omits", "minted-before", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "recorded", "fails", "minted-before", "unread", "ambiguous", 0.0004, None, "pending"),
    ("open", "recorded", "below-short", "minted-before", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-unread", "minted-before", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-covered", "minted-before", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "copys", "answers", "minted-before", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "copys", "omits", "minted-before", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "copys", "fails", "minted-before", "unread", "ambiguous", 0.0004, None, "pending"),
    ("open", "copys", "below-short", "minted-before", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "below-unread", "minted-before", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "below-covered", "minted-before", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "two", "answers", "minted-before", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "two", "omits", "minted-before", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "two", "fails", "minted-before", "unread", "ambiguous", 0.0004, None, "pending"),
    ("open", "two", "below-short", "minted-before", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "two", "below-unread", "minted-before", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "two", "below-covered", "minted-before", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "differs", "answers", "minted-before", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "differs", "omits", "minted-before", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "differs", "fails", "minted-before", "unread", "ambiguous", 0.0004, None, "pending"),
    ("open", "differs", "below-short", "minted-before", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "below-unread", "minted-before", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "below-covered", "minted-before", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "recorded", "answers", "reconnect", "recancelled", "canceled", 0.0006, None, "revoked"),
    ("open", "recorded", "omits", "reconnect", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "recorded", "fails", "reconnect", "unread", "ambiguous", 0.0004, None, "pending"),
    ("open", "recorded", "below-short", "reconnect", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-unread", "reconnect", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-covered", "reconnect", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "copys", "answers", "reconnect", "recancelled", "canceled", 0.0006, None, "revoked"),
    ("open", "copys", "omits", "reconnect", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "copys", "fails", "reconnect", "unread", "ambiguous", 0.0004, None, "pending"),
    ("open", "copys", "below-short", "reconnect", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "below-unread", "reconnect", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "copys", "below-covered", "reconnect", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "two", "answers", "reconnect", "recancelled", "canceled", 0.0006, None, "revoked"),
    ("open", "two", "omits", "reconnect", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "two", "fails", "reconnect", "unread", "ambiguous", 0.0004, None, "pending"),
    ("open", "two", "below-short", "reconnect", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "two", "below-unread", "reconnect", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "two", "below-covered", "reconnect", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "differs", "answers", "reconnect", "recancelled", "canceled", 0.0006, None, "revoked"),
    ("open", "differs", "omits", "reconnect", "marked", "ambiguous", 0.0004, "CRITICAL", "pending"),
    ("open", "differs", "fails", "reconnect", "unread", "ambiguous", 0.0004, None, "pending"),
    ("open", "differs", "below-short", "reconnect", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "below-unread", "reconnect", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "differs", "below-covered", "reconnect", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "recorded", "answers", "minted-external", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "recorded", "omits", "minted-external", "marked", "canceled", 0.0004, "CRITICAL", "pending"),
    ("open", "recorded", "fails", "minted-external", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-short", "minted-external", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-unread", "minted-external", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-covered", "minted-external", "covered", "canceled", 0.0004, None, "revoked"),
    ("open", "recorded", "answers", "early-external", "applied", "canceled", 0.0006, None, "revoked"),
    ("open", "recorded", "omits", "early-external", "marked", "canceled", 0.0004, "WARNING", "pending"),
    ("open", "recorded", "fails", "early-external", "unread", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-short", "early-external", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-unread", "early-external", "refuted", "canceled", 0.0004, None, "pending"),
    ("open", "recorded", "below-covered", "early-external", "covered", "canceled", 0.0004, None, "revoked"),
]

_ONE_DOOR_TXIDS = ("recorded", "copys", "none", "two", "differs")

_ONE_DOOR_BELOW = ("below-short", "below-unread", "below-covered")

_ONE_DOOR_READS = ("answers", "omits", "fails", *_ONE_DOOR_BELOW)

_ONE_DOOR_PASSES = (
    "startup",
    "re-read",
    "restart",
    "ledger-fails",
    "early-terminal",
    "fill-after-answer",
    "minted-before",
    "reconnect",
    "minted-external",
    "early-external",
)

_ONE_DOOR_DROPPED = {
    **{
        (ledger, "none", read, "startup"): "a row with no txid anywhere has no report a read could answer with"
        for ledger in ("open", "finished")
        for read in ("answers", *_ONE_DOOR_BELOW)
    },
    **{
        ("open", "none", read, "re-read"): (
            "marked at startup, and the filter leaves it out; a fill that arms the pass records its txid, the recorded shape"
        )
        for read in _ONE_DOOR_READS
    },
    **{
        ("finished", txid, read, "re-read"): (
            "a closed row enters the pass only through a fill, which records the copy's txid: the recorded shape, or two "
            "beside the row's own"
        )
        for txid in ("copys", "none", "differs")
        for read in _ONE_DOOR_READS
    },
    **{
        ("open", txid, read, "restart"): "an open row below the venue's figure is the startup shape, the open sweep's repair"
        for txid in _ONE_DOOR_TXIDS
        for read in _ONE_DOOR_READS
    },
    **{
        ("finished", txid, read, "restart"): (
            "the credit-0 fill recorded the copy's txid on the row: the recorded shape, or two beside the row's own"
        )
        for txid in ("copys", "none", "differs")
        for read in _ONE_DOOR_READS
    },
    **{
        ("open", txid, read, "ledger-fails"): "with the ledger unread the startup reads the venue for no row: the failed read"
        for txid in _ONE_DOOR_TXIDS
        for read in ("answers", "omits", *_ONE_DOOR_BELOW)
    },
    **{
        ("finished", txid, read, "ledger-fails"): (
            "never attached at construction, and the startup's settle skips whole on the failed ledger read: no writer "
            "reaches its intent"
        )
        for txid in _ONE_DOOR_TXIDS
        for read in _ONE_DOOR_READS
    },
    **{
        ("open", "none", read, pass_): "a row with no txid anywhere has no report a read could answer with"
        for pass_, reads in (("early-terminal", ("answers", *_ONE_DOOR_BELOW)), ("fill-after-answer", ("answers", "below-covered")))
        for read in reads
    },
    **{
        ("open", txid, read, "fill-after-answer"): "no read answered the row, so its fill closes nothing: the startup's tail"
        for txid in _ONE_DOOR_TXIDS
        for read in ("omits", "fails", "below-short", "below-unread")
    },
    **{
        ("finished", txid, read, pass_): "a finished row's terminal came before construction: the startup shape"
        for txid in _ONE_DOOR_TXIDS
        for read in _ONE_DOOR_READS
        for pass_ in ("early-terminal", "fill-after-answer", "early-external")
    },
    **{
        ("finished", txid, "below-short", "startup"): (
            "the answers row: a finished startup row's report reads below its ledger, the trade history short of it"
        )
        for txid in ("recorded", "copys", "two", "differs")
    },
    **{
        ("finished", txid, read, "restart"): "a credit-0 row's ledger reads 0.0, which no report reads below"
        for txid in ("recorded", "two")
        for read in _ONE_DOOR_BELOW
    },
    **{
        ("open", txid, "below-covered", "fill-after-answer"): (
            "the answers rows: a covered row is answered as a repaired one is, and its fill re-closes it alike"
        )
        for txid in ("recorded", "copys", "two", "differs")
    },
    **{
        ("open", "none", read, pass_): (
            "a row with no txid anywhere is marked at startup whatever its copy holds, and the pass's filter leaves it out: "
            "the startup rows"
        )
        for read in _ONE_DOOR_READS
        for pass_ in ("minted-before", "reconnect")
    },
    **{
        ("finished", txid, read, pass_): "the finished sweep reads no restored copy, minted or not: the startup shape"
        for txid in _ONE_DOOR_TXIDS
        for read in _ONE_DOOR_READS
        for pass_ in ("minted-before", "minted-external")
    },
    **{
        ("finished", txid, read, "reconnect"): "the pass reads a finished row only once a fill reached it: the re-read rows"
        for txid in _ONE_DOOR_TXIDS
        for read in _ONE_DOOR_READS
    },
    **{
        ("open", txid, read, pass_): (
            "an EXTERNAL copy is restored under the one txid its row recorded: a row recording none, two or another is no copy's"
        )
        for txid in ("copys", "none", "two", "differs")
        for read in _ONE_DOOR_READS
        for pass_ in ("minted-external", "early-external")
    },
}


def test_the_one_door_matrix_is_every_shape_but_the_ones_that_cannot_occur():
    shapes = {
        (ledger, txid, read, pass_)
        for ledger in ("open", "finished")
        for txid in _ONE_DOOR_TXIDS
        for read in _ONE_DOOR_READS
        for pass_ in _ONE_DOOR_PASSES
    }
    listed = [case[:4] for case in _ONE_DOOR_MATRIX]
    assert len(listed) == len(set(listed)) and not set(listed) & set(_ONE_DOOR_DROPPED)
    assert set(listed) | set(_ONE_DOOR_DROPPED) == shapes


@pytest.mark.parametrize(
    "ledger, txid, read, pass_, outcome, state, filled, level, intent",
    _ONE_DOOR_MATRIX,
    ids=["-".join(case[:4]) for case in _ONE_DOOR_MATRIX],
)
def test_a_restored_row_is_read_by_its_read_id_and_the_venues_report_alone_decides_it(
    tmp_path, request, ledger, txid, read, pass_, outcome, state, filled, level, intent
):
    earlier = NOW - timedelta(hours=4)
    journal = tmp_path / "journal"
    withdrawal = ledger == "finished" and pass_ == "startup"
    external = pass_ in ("minted-external", "early-external")
    prior_mint = pass_ in ("minted-before", "reconnect", "minted-external")
    read_id = _OTHER_TXID if txid == "differs" else _TXID
    _pending_plan_entry(tmp_path, earlier, n_intents=1)
    recorded = {"recorded": _TXID, "two": _TXID, "differs": _OTHER_TXID}.get(txid)
    _submitted_row(tmp_path, "O-restored", reduce_only=True, when=earlier, venue_order_id=recorded)
    base = 0.0 if pass_ == "restart" else 0.0004
    other = {"event": "fill", "at": earlier.isoformat(), "qty": 0.0004, "px": 30000.0, "venue_order_id": _OTHER_TXID}
    if pass_ == "restart":
        other["credited"] = 0.0
    update_submitted_row(
        journal,
        _boundary(earlier),
        "O-restored",
        state="ambiguous" if prior_mint else None,
        event=other if txid == "two" else None,
        add_filled_qty=base,
    )
    if withdrawal:
        update_submitted_row(journal, _boundary(earlier), "O-restored", state="filled", add_filled_qty=0.0006)
    if pass_ == "restart":
        credit_0 = {"event": "fill", "at": earlier.isoformat(), "qty": 0.0002, "px": 30000.0, "venue_order_id": _TXID}
        update_submitted_row(journal, _boundary(earlier), "O-restored", state="canceled", event={**credit_0, "credited": 0.0})
    # A finished row with fills outside the restored set, at a later boundary: the startup read is made, and
    # reaches back to the restored row's boundary only when that row's own read id asks for it.
    _submitted_row(tmp_path, "O-anchor", reduce_only=False, index=1, venue_order_id=_ANCHOR_TXID)
    update_submitted_row(journal, _boundary(NOW), "O-anchor", state="filled", add_filled_qty=0.001)
    strategy = {"strategy_id": _EXTERNAL} if external else {}
    if txid == "none":
        copy = _unaccepted_order("O-restored")
    elif external:
        copy = _resting_limit_order(_TXID, quantity="0.001", venue_order_id=_TXID, strategy_id=_EXTERNAL)
        copy.apply(_fill(_TXID, 0.0008, venue_order_id=VenueOrderId(_TXID), trade_id="T-before", **strategy))
    else:
        copy = _restored_order("O-restored", filled=0.0003 if withdrawal else 0.0008)
        if ledger == "finished" and pass_ != "re-read":
            copy.apply(_event(OrderCanceled, client_order_id="O-restored"))
    copy_id = str(copy.client_order_id)
    if prior_mint:
        copy.apply(_event(OrderCanceled, client_order_id=copy_id, reconciliation=True, **strategy))
    cache = StubCache(closed_orders=[copy]) if copy.is_closed else StubCache(open_orders=[copy])
    anchor = _report(_ANCHOR_TXID, OrderStatus.FILLED, filled_qty="0.001")
    closed = ledger == "finished" and not withdrawal
    early = pass_ in ("early-terminal", "early-external")
    status = OrderStatus.CANCELED if ledger == "finished" or early or pass_ == "minted-before" else OrderStatus.PARTIALLY_FILLED
    figure = "0.0005" if withdrawal else "0.0002" if read in _ONE_DOOR_BELOW else "0.0006"
    answer = _report(read_id, status, filled_qty=figure)
    # A read that omits the row's own txid answers its copy's where the two differ, the report a read by the copy finds.
    omitted = [_report(_TXID, status, filled_qty=figure), anchor] if txid == "differs" else [anchor]
    reports = {"omits": omitted, "fails": []}.get(read, [answer, anchor])
    if pass_ in ("re-read", "reconnect"):
        venue = _VenueOrders(_report(read_id, OrderStatus.PARTIALLY_FILLED, filled_qty="0.0004"), anchor)
    else:
        venue = _VenueOrders(*reports, raises=RuntimeError("timed out") if read == "fails" else None)
    history = {
        "below-unread": _VenueFills(raises=RuntimeError("timed out")),
        "below-covered": _VenueFills(_fill_report(read_id, "0.001" if withdrawal else "0.0004")),
    }.get(read, _VenueFills())
    if (outcome == "applied" and withdrawal) or outcome == "refuted":
        request.getfixturevalue("kill_trip_expected")
    cancel = _VenueCancel()
    client = StubClient(cache)
    ex = _executor(
        tmp_path,
        client=client,
        gate=_gate(tmp_path, GateLevel.REDUCE_ONLY),
        venue_orders=venue,
        venue_cancel=cancel,
        venue_fills=history,
        config=_cache_config(tmp_path),
    )
    if pass_ == "ledger-fails":

        def _unreadable(*args, **kwargs):
            raise OSError("read-only file system")

        request.getfixturevalue("monkeypatch").setattr(executor_module, "open_submitted_rows", _unreadable)
    terminal = _event(OrderCanceled, client_order_id=copy_id, **strategy)

    def _terminate(event):
        if external:
            _deliver_external_event(ex, client, event)
            return
        if not copy.is_closed:
            copy.apply(event)
        ex.on_order_event(event)

    with _executor_errors(level=logging.WARNING) as records:
        if early:
            _terminate(terminal)
            cache._open_orders.remove(copy)
            cache._closed_orders.append(copy)
        ex.on_timer(NOW)
        if pass_ == "fill-after-answer":
            ex.on_order_event(_fill("O-restored", 0.0002, venue_order_id=VenueOrderId(read_id), trade_id="T-credit-0"))
        if pass_ in ("ledger-fails", "fill-after-answer", "minted-external"):
            _terminate(terminal)
        if pass_ == "re-read":
            if txid in ("copys", "differs"):
                minted = _event(OrderCanceled, client_order_id="O-restored", reconciliation=True)
                copy.apply(minted)
                ex.on_order_event(minted)
            else:
                ex.on_order_event(_fill("O-restored", 0.0002, venue_order_id=VenueOrderId(_TXID), trade_id="T-credit-0"))
            if closed:
                canceled = _event(OrderCanceled, client_order_id="O-restored")
                copy.apply(canceled)
                ex.on_order_event(canceled)
        if pass_ == "reconnect":
            ex._evaluate(NOW)  # the gate read armed, as the idle refresh reads it: a return's arm reads it
            _reconnect(ex)
        if pass_ in ("re-read", "reconnect"):
            venue.reports = reports
            if read == "fails":
                venue._raises = RuntimeError("timed out")
            ex.on_timer(NOW + timedelta(seconds=5))

    row = _record(tmp_path, earlier)["submitted"][0]
    what = _NO_TXID if txid == "none" else f"the venue's order read has no order {read_id}"
    line = f"ledgered order O-restored matches no venue order -- {what}; its row is marked ambiguous"
    marks = [e["what"] for e in row["events"] if e.get("type") == "ambiguous"]
    figures = [e["venue_filled_qty"] for e in row["events"] if e.get("event") in ("reconciled", "withdrawn")]
    entry = _intent_entry(tmp_path, 0, earlier)
    assert (row["state"], row["filled_qty"], entry["outcome"]) == (state, pytest.approx(filled), intent)
    assert intent == "pending" or entry["filled_qty"] == pytest.approx(filled)
    # Every mirror this process holds for the row reads its ledgered figure, whichever id an event names it by.
    mirrors = [mirror["filled_qty"] for _, mirror in ex._attached.values() if mirror["client_order_id"] == "O-restored"]
    assert mirrors == [pytest.approx(row["filled_qty"])] * len(mirrors)
    assert (marks, [r.levelname for r in records if r.getMessage() == line]) == (
        ([what], [level]) if outcome == "marked" else ([], [])
    )
    withdrawn = outcome == "refuted" and (withdrawal or early)
    assert figures == ([float(answer.filled_qty)] if outcome in ("applied", "recancelled") or withdrawn else [])
    assert float(copy.filled_qty) not in (row["filled_qty"], *figures)
    recancels = (pass_ == "reconnect" or pass_ == "re-read" and txid in ("copys", "differs")) and read not in ("omits", "fails")
    assert cancel.calls == ([(read_id, INSTRUMENT_IDS["BTC/EUR"])] if ledger == "open" and recancels else [])
    assert _kill_file(tmp_path).exists() == ((outcome == "applied" and withdrawal) or outcome == "refuted")
    assert (ex._reconciliation_refusal is not None) == (read == "fails" and pass_ not in ("re-read", "reconnect", "ledger-fails"))
    since = _boundary(NOW if txid == "none" else earlier) - timedelta(hours=1)
    # With the ledger unread no row asks for the read: the one made is the classification's, from the pass's own `now`.
    unledgered = [NOW - timedelta(hours=1)]
    assert venue.calls == {"re-read": [since, since], "reconnect": [since, since], "ledger-fails": unledgered}.get(pass_, [since])

    if outcome == "marked" and pass_ == "re-read":
        later = _fill("O-restored", 0.0001, venue_order_id=VenueOrderId(read_id), trade_id="T-later")
        ex.on_order_event(later)
        ex.on_timer(NOW + timedelta(seconds=10))
        assert len(venue.calls) == 2  # the marked row is left out of the pass the later fill armed
    if outcome in ("marked", "unread", "refuted", "covered"):
        _terminate(_event(OrderCanceled, client_order_id=copy_id, **strategy))
        answered = outcome == "covered" or pass_ == "reconnect" and outcome in ("marked", "unread")
        row = _record(tmp_path, earlier)["submitted"][0]
        entry = _intent_entry(tmp_path, 0, earlier)
        assert (row["state"], entry["outcome"]) == (
            "canceled" if ledger == "open" else state,
            intent if intent != "pending" else "revoked" if answered else "pending",
        )
        assert entry["outcome"] == "pending" or entry["filled_qty"] == pytest.approx(row["filled_qty"])


# The reads of a row's txid, the restored set or a Cache copy other than through `_read_id`, per function; which arm of a sweep reads is the matrix's.
_ONE_DOOR_NAMES = frozenset({"_row_venue_order_id", "_row_venue_order_ids", "_cached_order", "_cache_lookup", "_restored"})

_ONE_DOOR_LOOKUPS = frozenset({"_cached_order", "_cache_lookup"})

_ONE_DOOR_CACHE_ACCESSORS = frozenset({"order", "client_order_id"})

_ONE_DOOR_COPY_FIGURES = frozenset({"filled_qty", "status"})

_ONE_DOOR_TXID_KEY = "venue_order_id"

_ONE_DOOR_CALLERS = {
    ("__init__", "_restored"): "the restored set's empty start, before `_read_restored` fills it",
    ("_read_restored", "_restored"): "the restored set itself, read from the Cache at construction",
    ("_read_restored", "_row_venue_order_id"): "the ledger's own txid map, attaching a restored copy to its row",
    ("_adopt_resting_orders", "_restored"): "whether a resting copy is restored, deciding its cancel, not its row's figure",
    ("_adopt_resting_orders", "_row_venue_order_id"): "the ledger's own txid map, finding a resting order's row",
    ("_read_id", "_restored"): "the one door itself: the copy's txid where the row recorded none",
    ("_read_id", "_row_venue_order_id"): "the one door itself: the row's own txid first",
    ("_restored_row", "_restored"): "membership of the restored set",
    ("_restored_row", "_row_venue_order_id"): "an EXTERNAL copy is restored under the txid its row recorded",
    ("_row_venue_order_id", "_row_venue_order_ids"): "the single txid is read off the set of them",
    ("_row_venue_order_ids", f"[{_ONE_DOOR_TXID_KEY!r}]"): "the ledger's txid key, read in this one place",
    ("_unmatchable_what", "_row_venue_order_ids"): "the mark's text names every txid the row recorded",
    ("_trip_on_fill", "_row_venue_order_id"): "a label: the kill reason names the txid the row recorded",
    ("_cached_order", "_cache_lookup"): "the minted-terminal filter over the lookup",
    ("_cache_lookup", "_cache.order"): "the lookup itself, by the row's own id",
    ("_cache_lookup", "_cache.client_order_id"): "the lookup itself, by txid through the Cache's own index",
    (
        "_never_answered",
        "_cache_lookup",
    ): "whether the copy was minted closed or rests on an unanswered cancel, the re-read pass's population",
    ("_read_venue_orders", "_cached_order"): "whether a row the venue is not asked over needs the read all the same",
    (
        "_reconcile_adopted_rows",
        "_cached_order",
    ): "a row outside the restored set is reconciled from it, and its presence routes a mint",
    ("_reconcile_adopted_rows", "_cache_lookup"): "the Cache order's own id, re-attaching a row a report repaired",
    ("_reconcile_adopted_rows", "copy.filled_qty"): "a row outside the restored set is repaired from its Cache order's figure",
    ("_reconcile_adopted_rows", "copy.status"): (
        "a row outside the restored set takes its Cache order's status; a restored copy's closed status routes its row to "
        "the cancel by txid and names it in the line"
    ),
    (
        "_reconcile_finished_rows",
        "_cached_order",
    ): "a row outside the restored set is checked against it; a restored row's presence",
    ("_reconcile_finished_rows", "copy.filled_qty"): "a row outside the restored set is checked against its Cache order's figure",
    ("_reconcile_finished_rows", "_cache_lookup"): "the copy's own id, re-attaching a restored row the upward arm repaired",
    ("_venue_terminal_state", "_cache.order"): "the event path: the order a venue event was applied to",
    ("_venue_terminal_state", "copy.status"): "the event path: the status the venue's event put on the order",
    ("_fill_credit", "_cache.order"): "the event path: the replay cap on a row outside the restored set",
    ("_fill_credit", "copy.filled_qty"): "the event path: what the Cache's order holds beyond a row the pass repaired",
    ("_left_unanswered", "_cache.order"): "the event path: whether a late acceptance left its order on an unanswered cancel",
    ("_resting_order", "_cache.order"): "the event path: whether a refused cancel's order still rests, deciding a page alone",
    (
        "_net_foreign_fill",
        "_cache_lookup",
    ): "whose strategy a late-filling row's Cache order carries, deciding the netting and no row's figure",
}

# Every writer of a plan intent, per function: a restored row's intent is written only from `_answered`.
_INTENT_WRITER = "update_plan_intent"

_INTENT_WRITERS = {
    "_journal_intent": "the running plan's own intents, which no restored row belongs to",
    "_settle_pending_intents": "the startup's settle, a restored row's intent only from `_answered`",
    "_settle_restored_intent": "a restored row's terminal, only from `_answered`",
}


def _one_door_callers() -> set[tuple[str, str]]:
    found: set[tuple[str, str]] = set()

    def cache(node, aliases):
        return isinstance(node, ast.Attribute) and node.attr == "_cache" or isinstance(node, ast.Name) and node.id in aliases

    def lookup(node, aliases):
        return (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and (
                node.func.attr in _ONE_DOOR_LOOKUPS
                or node.func.attr in _ONE_DOOR_CACHE_ACCESSORS
                and cache(node.func.value, aliases)
            )
        )

    names = _ONE_DOOR_NAMES | {_INTENT_WRITER}

    def read(node, aliases, copies):
        if isinstance(node, ast.Name) and node.id in names:
            return node.id
        if isinstance(node, ast.alias) and node.name in names and node.asname not in (None, node.name):
            return node.name  # an import under another name, whose calls no read below would see
        if isinstance(node, ast.Constant) and node.value in names:
            return node.value  # `getattr` or `globals()` by the name
        if isinstance(node, ast.Attribute):
            if node.attr in names:
                return node.attr
            if node.attr in _ONE_DOOR_CACHE_ACCESSORS and cache(node.value, aliases):
                return f"_cache.{node.attr}"
            if node.attr in _ONE_DOOR_COPY_FIGURES and isinstance(node.value, ast.Name) and node.value.id in copies:
                return f"copy.{node.attr}"
        key = node.slice if isinstance(node, ast.Subscript) and isinstance(node.ctx, ast.Load) else None
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get" and node.args:
            key = node.args[0]
        if isinstance(key, ast.Constant) and key.value == _ONE_DOOR_TXID_KEY:
            return f"[{_ONE_DOOR_TXID_KEY!r}]"
        return None

    def walk(node, owner, aliases, copies):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                assigns = [n for n in ast.walk(child) if isinstance(n, ast.Assign)]
                handles = {t.id for n in assigns if cache(n.value, set()) for t in n.targets if isinstance(t, ast.Name)}
                held = {
                    t.id
                    for n in assigns
                    if any(lookup(c, handles) for c in ast.walk(n.value))
                    for t in n.targets
                    if isinstance(t, ast.Name)
                }
                walk(child, child.name if owner is None else f"{owner}.{child.name}", handles, held)
                continue
            name = read(child, aliases, copies)
            if name is not None:
                found.add((owner or "<module>", name))
            walk(child, owner, aliases, copies)

    walk(ast.parse(Path(executor_module.__file__).read_text()), None, set(), set())
    return found


def test_every_read_of_a_rows_txid_or_its_cache_copy_goes_through_the_one_door_and_every_intent_writer_is_listed():
    found = _one_door_callers()
    writers = {owner for owner, name in found if name == _INTENT_WRITER}
    found -= {(owner, _INTENT_WRITER) for owner in writers}
    assert sorted(writers - set(_INTENT_WRITERS)) == [], (
        f"{sorted(writers - set(_INTENT_WRITERS))} write a plan intent -- a restored row's intent is written only once a "
        "venue report of this process has answered it since its last fill or mint (`_answered`); write it through "
        "`_settle_restored_intent`, or list the writer in `_INTENT_WRITERS` with its reason"
    )
    assert sorted(set(_INTENT_WRITERS) - writers) == [], "an entry no function calls any more leaves `_INTENT_WRITERS`"
    elsewhere = sorted(
        path.name
        for path in Path(executor_module.__file__).parent.rglob("*.py")
        if path.name not in ("executor.py", "execledger.py") and _INTENT_WRITER in path.read_text()
    )
    assert elsewhere == [], f"{elsewhere} name `{_INTENT_WRITER}`, which the walk above reads in the executor alone"
    unlisted = sorted(found - set(_ONE_DOOR_CALLERS))
    assert unlisted == [], (
        f"{unlisted} read a row's txid or its Cache copy directly -- the one door: every ledgered row either pass reads "
        "is read at the venue by `_read_id`, and a restored row's figure and status come from the venue's report alone; "
        "read it through `_read_id`, or list the caller in `_ONE_DOOR_CALLERS` with the reason it reads no row at the venue"
    )
    assert sorted(set(_ONE_DOOR_CALLERS) - found) == [], "an entry no function calls any more leaves `_ONE_DOOR_CALLERS`"
