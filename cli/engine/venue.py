from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from datetime import datetime

from cli.logging import get_logger

logger = get_logger("engine.venue")

_BASE_URL = "https://api.kraken.com/0/public/SystemStatus"
# Bounds each socket operation, never the request: the connect to each resolved address, the TLS handshake and every read
# of the answer take it afresh, and the name lookup is outside it.
_TIMEOUT_SECONDS = 4
_CAUSE_MAX_CHARS = 200

# The only value that permits submission, kept as an allowlist of ONE: a denylist would silently
# permit whatever venue state it failed to enumerate.
_OK_STATUS = "online"


@dataclass(frozen=True)
class VenueStatus:
    """One reading of Kraken's venue status; `ok` is the only field that may permit, `read_failed` may only have the venue
    asked again, `status` says why."""

    status: str  # Kraken's own string, or "unreachable" (transport) / "unreadable" (bad body)
    ok: bool
    observed_at: datetime

    @property
    def read_failed(self) -> bool:
        """No word of Kraken's was read. False for a maintenance, which is an answer."""
        return self.status in ("unreachable", "unreadable")


def _cause(exc: Exception) -> str:
    if isinstance(exc, urllib.error.HTTPError):
        return f"HTTP {exc.code}"
    if isinstance(exc, urllib.error.URLError) and isinstance(exc.reason, Exception):
        exc = exc.reason
    return f"{type(exc).__name__}: {exc}"


def read_system_status(*, now: datetime, opener=urllib.request.urlopen, timeout: float = _TIMEOUT_SECONDS) -> VenueStatus:
    """Read Kraken's public SystemStatus; never raises -- every failure becomes `ok=False`, since a caller may hold the
    live trade key and an unknown venue state must reach its gate as a refusal, never as an exception at a submission site.
    Each failure logs one line, a WARNING because the engine's ERROR lines page, and never the answer's body, since an edge's
    error page can quote this host's own address.
    """
    started = time.monotonic()

    def failed(status: str, cause: str) -> VenueStatus:
        elapsed = time.monotonic() - started
        logger.warning("Kraken's system status could not be read: %s after %.1f s, %s", status, elapsed, cause[:_CAUSE_MAX_CHARS])
        return VenueStatus(status=status, ok=False, observed_at=now)

    try:
        with opener(_BASE_URL, timeout=timeout) as response:
            payload = json.load(response)
    except OSError as exc:  # URLError, HTTPError, TimeoutError and the TLS errors among them
        return failed("unreachable", _cause(exc))
    except Exception as exc:  # noqa: BLE001 -- a malformed body must refuse, never propagate
        return failed("unreadable", _cause(exc))

    if not isinstance(payload, dict):
        return failed("unreadable", f"the answer is a JSON {type(payload).__name__}")
    if payload.get("error"):
        # Kraken answers HTTP 200 with errors carried in the body.
        return failed("unreadable", f"Kraken answered {payload['error']!r}")
    result = payload.get("result")
    status = result.get("status") if isinstance(result, dict) else None
    if not isinstance(status, str) or not status:
        return failed("unreadable", "the answer carries no status")
    return VenueStatus(status=status, ok=status == _OK_STATUS, observed_at=now)
