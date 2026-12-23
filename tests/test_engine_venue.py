from __future__ import annotations

import io
import json
import logging
import re
import socket
import urllib.error
from contextlib import contextmanager
from datetime import datetime, timezone

import pytest

from cli.engine.venue import read_system_status

NOW = datetime(2026, 8, 11, 12, 0, tzinfo=timezone.utc)


def _opener_returning(payload: dict):
    @contextmanager
    def opener(url, timeout=None):
        yield io.BytesIO(json.dumps(payload).encode())

    return opener


def test_online_is_the_only_ok_status():
    st = read_system_status(now=NOW, opener=_opener_returning({"error": [], "result": {"status": "online"}}))
    assert st.ok is True
    assert st.status == "online"
    assert st.observed_at == NOW


def test_maintenance_is_not_ok():
    st = read_system_status(now=NOW, opener=_opener_returning({"error": [], "result": {"status": "maintenance"}}))
    assert st.ok is False
    assert st.status == "maintenance"


def test_cancel_only_is_not_ok():
    st = read_system_status(now=NOW, opener=_opener_returning({"error": [], "result": {"status": "cancel_only"}}))
    assert st.ok is False


def test_an_unknown_status_is_not_ok():
    # Fail closed on a value we have never seen rather than assuming it is benign.
    st = read_system_status(now=NOW, opener=_opener_returning({"error": [], "result": {"status": "wibble"}}))
    assert st.ok is False
    assert st.status == "wibble"


def test_krakens_error_array_is_not_ok_even_on_http_200():
    # Kraken returns HTTP 200 with errors in the body — the trap cli/ohlc/fetch.py documents.
    st = read_system_status(now=NOW, opener=_opener_returning({"error": ["EGeneral:Invalid"], "result": {"status": "online"}}))
    assert st.ok is False


def test_a_transport_failure_is_not_ok_and_does_not_raise():
    @contextmanager
    def failing(url, timeout=None):
        raise urllib.error.URLError("no route to host")
        yield  # pragma: no cover

    st = read_system_status(now=NOW, opener=failing)
    assert st.ok is False
    assert st.status == "unreachable"


def test_a_malformed_body_is_not_ok_and_does_not_raise():
    @contextmanager
    def garbage(url, timeout=None):
        yield io.BytesIO(b"<html>502 Bad Gateway</html>")

    st = read_system_status(now=NOW, opener=garbage)
    assert st.ok is False
    assert st.status == "unreadable"


def test_a_missing_status_key_is_not_ok():
    st = read_system_status(now=NOW, opener=_opener_returning({"error": [], "result": {}}))
    assert st.ok is False
    assert st.status == "unreadable"


def test_a_json_array_body_is_not_ok_and_does_not_raise():
    @contextmanager
    def array_body(url, timeout=None):
        yield io.BytesIO(b"[1,2,3]")

    st = read_system_status(now=NOW, opener=array_body)
    assert st.ok is False
    assert st.status == "unreadable"


def test_a_body_with_no_result_key_is_not_ok_and_does_not_raise():
    @contextmanager
    def no_result_key(url, timeout=None):
        yield io.BytesIO(b'{"error": []}')

    st = read_system_status(now=NOW, opener=no_result_key)
    assert st.ok is False
    assert st.status == "unreadable"


def _raising(exc: Exception):
    def opener(url, timeout=None):
        raise exc

    return opener


def _answering(body: bytes):
    @contextmanager
    def opener(url, timeout=None):
        yield io.BytesIO(body)

    return opener


@pytest.mark.parametrize(
    ("opener", "status", "cause"),
    [
        pytest.param(
            _raising(urllib.error.URLError(socket.gaierror(-3, "Temporary failure in name resolution"))),
            "unreachable",
            "gaierror: [Errno -3] Temporary failure in name resolution",
            id="dns",
        ),
        pytest.param(_raising(TimeoutError("timed out")), "unreachable", "TimeoutError: timed out", id="slow-answer"),
        pytest.param(_answering(b"<html>203.0.113.7</html>"), "unreadable", "JSONDecodeError", id="html"),
        pytest.param(_answering(b'{"error":["EService:Unavailable"]}'), "unreadable", "EService:Unavailable", id="error-envelope"),
        pytest.param(_answering(b'["203.0.113.7"]'), "unreadable", "a JSON list", id="array"),
        pytest.param(_answering(b'{"error":[],"result":{}}'), "unreadable", "carries no status", id="no-status"),
    ],
)
def test_a_failed_read_logs_one_warning_naming_its_cause_and_not_the_body(caplog, opener, status, cause):
    st = read_system_status(now=NOW, opener=opener)
    assert (st.status, st.ok, st.read_failed) == (status, False, True)
    (record,) = caplog.records
    assert (record.name, record.levelname) == ("zcrypto.engine.venue", "WARNING")
    message = record.getMessage()
    assert re.search(status + r" after \d+\.\d s, ", message)
    assert cause in message
    assert "203.0.113.7" not in message


def test_an_http_error_logs_its_code_and_not_its_page(caplog):
    error = urllib.error.HTTPError("https://example.invalid", 503, "Service Unavailable", {}, io.BytesIO(b"203.0.113.7"))
    st = read_system_status(now=NOW, opener=_raising(error))
    error.close()
    assert st.status == "unreachable"
    assert caplog.records[0].getMessage().endswith(", HTTP 503")


def test_a_long_error_from_the_venue_is_cut_in_the_log(caplog):
    read_system_status(now=NOW, opener=_opener_returning({"error": ["E" * 5000]}))
    assert len(caplog.records[0].getMessage()) < 300


@pytest.mark.parametrize("word", ["online", "maintenance", "cancel_only", "post_only"])
def test_an_answer_is_no_failed_read_and_logs_nothing(caplog, word):
    caplog.set_level(logging.DEBUG, logger="zcrypto.engine.venue")
    st = read_system_status(now=NOW, opener=_opener_returning({"error": [], "result": {"status": word}}))
    assert st.read_failed is False
    assert caplog.records == []
