from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

from cli.engine.venue import VenueStatus, read_system_status

ARM_FILE = "armed"
KILL_FILE = "kill"
RESTART_HOLD_FILE = "restart-hold"

_EXEC_SUBDIR = "exec"

# A failed venue read is asked once more unless the reading before it refused: every ask is up to one connection attempt per
# resolved address on the per-IP budget the capture daemon reconnects on, so an outage's later reads stay one ask each. An ask
# that ran `_RETRY_WITHIN_SECONDS` or longer is not repeated, since both hold the node's main thread.
_RETRY_PAUSE_SECONDS = 1.0
_RETRY_WITHIN_SECONDS = 5.0

# The committed record of nautilus versions whose attended order-semantics pass actually ran. It
# lives beside this module rather than under infra/ because the engine image copies only cli/ --
# a record the running engine cannot read is no gate at all. The engine Ansible role reads this
# SAME file from the controller tree, so the two guards can never disagree about what is verified.
_VERIFIED_RECORD = Path(__file__).with_name("order-semantics-verified.json")


def _verified_nautilus_versions() -> frozenset[str]:
    """Read the record. Fails CLOSED to the empty set: an unreadable or malformed record means we
    cannot show a version was verified, and the gate must then refuse rather than assume."""
    try:
        loaded = json.loads(_VERIFIED_RECORD.read_text())["verified_nautilus_versions"]
    except Exception:  # noqa: BLE001 -- any failure to read the record must refuse, never propagate
        return frozenset()
    if not isinstance(loaded, list) or not all(isinstance(v, str) for v in loaded):
        return frozenset()
    return frozenset(loaded)


def _installed_nautilus_version() -> str:
    """The version the RUNNING interpreter would trade with -- the only one that matters here; the
    pyproject pin is what the Ansible backstop checks, and the two can differ on a host whose image
    predates the pin. Imported lazily: nautilus costs ~1 s and `zcrypto --help` must never pay it
    (no gate is constructed on that path). Fails CLOSED to '' -- in no record, so refused."""
    try:
        import nautilus_trader

        return str(nautilus_trader.__version__)
    except Exception:  # noqa: BLE001 -- an unimportable adapter is not a version we can verify
        return ""


class GateLevel:
    """What may be submitted right now. Ordered least- to most-permissive."""

    NONE = "none"
    REDUCE_ONLY = "reduce_only"
    FULL = "full"


LEVEL_CODE: dict[str, int] = {GateLevel.NONE: 0, GateLevel.REDUCE_ONLY: 1, GateLevel.FULL: 2}


def exec_dir(state_dir: Path) -> Path:
    """The control-file directory. Presence is the whole protocol -- contents are informational."""
    return Path(state_dir) / _EXEC_SUBDIR


@dataclass(frozen=True)
class GateVerdict:
    """`reasons` is a TUPLE, not a single string, and carries EVERY condition that restricted the
    level -- several routinely apply at once (the disarmed resting state has both an absent arm
    file and a restart hold), and reporting only the first sends an operator to fix one condition
    while still refused. Order is declaration order in `evaluate`, so output is deterministic."""

    level: str
    reasons: tuple[str, ...]
    inputs: dict = field(default_factory=dict)

    @property
    def armed(self) -> bool:
        """Both arming keys present at this evaluation, the config flag and the arm file."""
        return bool(self.inputs.get("armed_in_config") and self.inputs.get("arm_file"))


class ExecutionGate:
    """The single predicate every submission must pass.

    It writes no file and waits only on a stale venue snapshot, for the one or two asks `_venue` makes, so that
    callers evaluate it immediately before EVERY submission rather than once per cycle: a resting post-only order
    that later crosses is a second submission decision, taken minutes after cycle entry, by which time the arm
    file, the kill file and the venue may all have changed."""

    def __init__(
        self,
        *,
        armed_in_config: bool,
        state_dir: Path,
        venue_reader=read_system_status,
        snapshot_max_age_seconds: float = 30.0,
        nautilus_version_reader=None,
    ) -> None:
        self._armed_in_config = armed_in_config
        self._dir = exec_dir(state_dir)
        self._venue_reader = venue_reader
        self._max_age = snapshot_max_age_seconds
        self._snapshot: VenueStatus | None = None
        # Held as None rather than defaulting to the function object, so the module global is
        # looked up when it is USED. A default argument binds at def time, which would make the
        # resolver unpatchable for tests that are about some other gate input entirely.
        self._nautilus_version_reader = nautilus_version_reader

    def _present(self, name: str, *, fail_open: bool) -> bool:
        """Presence of one control file. The arm file fails closed by reading ABSENT on any doubt; the kill
        and restart-hold files fail closed by reading PRESENT on any doubt -- opposite directions, both
        deliberate, because PRESENCE is what arms the first and ABSENCE is what permits the second. The
        fail-open pair reads `os.lstat` rather than `Path.exists()`, which swallows every `OSError` and
        `ValueError` into `False` so that "can't tell" would permit: only `FileNotFoundError` reads as
        absent, and `ValueError` is caught beside `OSError` because `os.lstat` raises it for an embedded
        NUL."""
        path = self._dir / name
        if not fail_open:
            try:
                return path.exists()
            except OSError:
                return False
        try:
            os.lstat(path)
        except FileNotFoundError:
            return False
        except OSError, ValueError:
            return True  # can't tell -> assume present -> refuse
        return True

    def _venue(self, now: datetime) -> VenueStatus:
        snap = self._snapshot
        if snap is not None:
            # Valid iff `now` is at or after the cached reading AND within the bound -- NOT just
            # `delta <= max_age`. A clock that has stepped backwards makes delta negative, which
            # satisfies `<= max_age` for any max_age, so the old snapshot (however permissive) is
            # returned as still fresh and the reader is never called again. The floor forces a
            # re-read whenever `now` is not sequenced after the reading it would be trusting.
            delta = (now - snap.observed_at).total_seconds()
            if 0 <= delta <= self._max_age:
                return snap
        permitted = snap is None or snap.ok
        started = time.monotonic()
        snap = self._ask_venue(now)
        if snap.read_failed and permitted and time.monotonic() - started < _RETRY_WITHIN_SECONDS:
            time.sleep(_RETRY_PAUSE_SECONDS)
            snap = self._ask_venue(now)
        self._snapshot = snap
        return snap

    def _ask_venue(self, now: datetime) -> VenueStatus:
        try:
            snap = self._venue_reader(now=now)
        except Exception:  # noqa: BLE001 -- a raising reader must refuse, never propagate
            snap = VenueStatus(status="unreachable", ok=False, observed_at=now)
        # A reader that RETURNS garbage is as dangerous as one that raises: `venue.ok` on a None
        # would raise AttributeError out of evaluate(), and at a 00090 submission site an
        # unhandled exception is not a refusal -- it has no safe direction. Validate the type, and
        # validate the one field evaluate() subtracts against `now`: a naive `observed_at` raises
        # `TypeError: can't subtract offset-naive and offset-aware datetimes` the instant it meets
        # an aware `now`, in both the age computation below and the cache check above -- the same
        # unhandled-exception-at-a-submission-site problem as a bad type, so the same fallback.
        # Python's own definition of naive is `tzinfo is None OR utcoffset() is None` -- a tzinfo
        # object that itself returns None from utcoffset() is still naive by that rule and still
        # raises the identical TypeError, so check utcoffset() rather than tzinfo alone; it
        # subsumes the plain `tzinfo is None` case for free (datetime.utcoffset() returns None
        # whenever tzinfo is None, without raising).
        if not isinstance(snap, VenueStatus) or snap.observed_at.utcoffset() is None:
            snap = VenueStatus(status="unreadable", ok=False, observed_at=now)
        return snap

    def evaluate(self, now: datetime) -> GateVerdict:
        # The venue first: its read can take seconds, and a kill file placed meanwhile must reach this verdict.
        venue = self._venue(now)
        armed_file = self._present(ARM_FILE, fail_open=False)
        kill = self._present(KILL_FILE, fail_open=True)
        hold = self._present(RESTART_HOLD_FILE, fail_open=True)
        # The second half of the arming backstop. The Ansible role refuses a CONVERGE that would
        # render exec_armed=true on a version whose attended order-semantics pass has not run; this
        # refuses the ARMING itself. Neither subsumes the other -- arming takes two keys, and the
        # arm file is placed by hand long after any converge, so a host that converged armed on a
        # verified version and later took a newer image would otherwise arm on an unverified
        # adapter with nothing objecting. Do not delete one as duplicative of the other.
        reader = self._nautilus_version_reader or _installed_nautilus_version
        try:
            running_nautilus = str(reader() or "")
        except Exception:  # noqa: BLE001 -- a raising reader must refuse, never propagate
            running_nautilus = ""
        nautilus_verified = running_nautilus in _verified_nautilus_versions()
        # Unclamped on purpose: a negative age (the venue reading is dated AFTER `now`) is an
        # anomaly an operator needs to see, not a value to floor away to a reassuring 0.0.
        age = (now - venue.observed_at).total_seconds()

        reasons: list[str] = []
        level = GateLevel.FULL

        # Declaration order IS the reported order. Each condition appends independently; none
        # short-circuits, because the caller needs the complete picture.
        if kill:
            reasons.append("kill_switch")
            level = GateLevel.NONE
        if not self._armed_in_config:
            reasons.append("config_not_armed")
            level = GateLevel.NONE
        if not armed_file:
            reasons.append("arm_file_absent")
            level = GateLevel.NONE
        if not venue.ok:
            reasons.append("venue_not_online")
            level = GateLevel.NONE
        if not nautilus_verified:
            reasons.append("nautilus_unverified")
            level = GateLevel.NONE
        if hold:
            reasons.append("restart_hold")
            if level != GateLevel.NONE:
                level = GateLevel.REDUCE_ONLY

        return GateVerdict(
            level=level,
            reasons=tuple(reasons),
            inputs={
                "armed_in_config": self._armed_in_config,
                "arm_file": armed_file,
                "kill_file": kill,
                "restart_hold": hold,
                "venue_status": venue.status,
                "venue_snapshot_age_seconds": age,
                "nautilus_version": running_nautilus,
                "nautilus_verified": nautilus_verified,
            },
        )


def write_restart_hold(state_dir: Path, started_at: datetime) -> Path:
    """Latch `reduce_only` for this process. Written unconditionally on every engine start.

    After a restart -- a converge, a supervisor healing a start the node aborted, a host reboot -- what
    has NOT been re-established is the engine's belief about what it holds, so holding at
    reduce-only until a human says otherwise is the honest response. Nothing in this module
    removes it; a later spec may add a further PRECONDITION to clearing (e.g. reconciliation
    agrees), never a path that clears it without the human.

    The timestamp is informational: it lets an operator tell which restart the marker belongs to.
    """
    d = exec_dir(state_dir)
    d.mkdir(parents=True, exist_ok=True)
    path = d / RESTART_HOLD_FILE
    path.write_text(started_at.isoformat())
    return path
