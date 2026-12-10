"""The real client against a loopback peer that completes the opening handshake, streams text frames and never reads
again, so a cancelled stream's closing handshake is never answered and only the client's close timeout ends it."""

import asyncio
import base64
import contextlib
import functools
import hashlib
import itertools
import json
import re
import struct
import time
from collections.abc import AsyncIterator
from urllib.parse import urlsplit

import polars as pl

from cli.capture import command
from cli.capture.ws_client import CaptureClient

# Between the client's close timeout and websockets' default of ten seconds, Docker's default stop grace.
_SHUTDOWN_BOUND_SECONDS = 5.0
_WS_ACCEPT_GUID = b"258EAFA5-E914-47DA-95CA-C5AB0DC85B11"
_HEARTBEAT = json.dumps({"channel": "heartbeat"})
_TRADE = json.dumps(
    {
        "channel": "trade",
        "type": "update",
        "data": [
            {
                "symbol": "BTC/EUR",
                "side": "buy",
                "price": 100.5,
                "qty": 0.01,
                "ord_type": "market",
                "trade_id": 7,
                "timestamp": "2026-07-08T14:00:01.000000Z",
            }
        ],
    }
)


def _text_frame(payload: str) -> bytes:
    data = payload.encode()
    assert len(data) < 1 << 16
    header = struct.pack("!BB", 0x81, len(data)) if len(data) < 126 else struct.pack("!BBH", 0x81, 126, len(data))
    return header + data


def _loopback(uri: str) -> str:
    assert urlsplit(uri).hostname == "127.0.0.1", f"a loopback case refuses {uri}"
    return uri


@contextlib.asynccontextmanager
async def _peer_that_never_answers_the_close(*first: str) -> AsyncIterator[str]:
    async def serve(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            request = await reader.readuntil(b"\r\n\r\n")
            key = re.search(rb"(?im)^sec-websocket-key:\s*(\S+)", request).group(1)
            accept = base64.b64encode(hashlib.sha1(key + _WS_ACCEPT_GUID).digest())
            writer.write(
                b"HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                b"Sec-WebSocket-Accept: " + accept + b"\r\n\r\n"
            )
            for payload in itertools.chain(first, itertools.repeat(_HEARTBEAT)):
                writer.write(_text_frame(payload))
                await writer.drain()
                await asyncio.sleep(0.01)
        except ConnectionError:
            pass
        finally:
            writer.close()

    server = await asyncio.start_server(serve, "127.0.0.1", 0)
    try:
        host, port = server.sockets[0].getsockname()[:2]
        yield f"ws://{host}:{port}"
    finally:
        server.close()
        server.abort_clients()
        await server.wait_closed()


def test_a_cancelled_stream_closes_inside_the_bound_when_the_peer_never_answers_the_close():
    async def scenario() -> tuple[asyncio.Task, bool, float]:
        async with _peer_that_never_answers_the_close() as uri:
            client = CaptureClient(["BTC/EUR"], 100, uri=_loopback(uri))
            received = asyncio.Event()

            async def consume() -> None:
                async for _ in client.stream():
                    received.set()

            task = asyncio.create_task(consume())
            await asyncio.wait_for(received.wait(), _SHUTDOWN_BOUND_SECONDS)
            task.cancel()
            started = time.monotonic()
            done, _ = await asyncio.wait({task}, timeout=_SHUTDOWN_BOUND_SECONDS)
            return task, task in done, time.monotonic() - started

    task, closed, elapsed = asyncio.run(scenario())
    assert closed, f"the cancelled stream was still closing after {elapsed:.2f} s"
    assert task.cancelled()


def test_a_cancelled_run_flushes_its_rows_to_a_part_inside_the_bound(tmp_path, monkeypatch):
    monkeypatch.delenv("ZCRYPTO_METRICS_PORT", raising=False)
    data_dir = tmp_path / "segments"

    async def scenario() -> tuple[bool, float]:
        async with _peer_that_never_answers_the_close(_TRADE) as uri:
            monkeypatch.setattr(command, "CaptureClient", functools.partial(CaptureClient, uri=_loopback(uri)))
            appended = asyncio.Event()
            handle = command._handle_trade_message

            def handle_and_note(msg, writers, watermark):
                handle(msg, writers, watermark)
                appended.set()

            monkeypatch.setattr(command, "_handle_trade_message", handle_and_note)
            run = asyncio.create_task(command._run(["BTC/EUR"], 100, data_dir, None, None))
            await asyncio.wait_for(appended.wait(), _SHUTDOWN_BOUND_SECONDS)
            run.cancel()
            started = time.monotonic()
            done, _ = await asyncio.wait({run}, timeout=_SHUTDOWN_BOUND_SECONDS)
            if run in done:
                run.result()
            return run in done, time.monotonic() - started

    stopped, elapsed = asyncio.run(scenario())
    assert stopped, f"the cancelled run was still shutting down after {elapsed:.2f} s"
    parts = list((data_dir / "BTC/EUR" / "trades" / "2026" / "07" / "08").glob("14.part*.parquet"))
    assert parts, "the cancelled run flushed no part"
    assert pl.concat([pl.read_parquet(p) for p in parts])["trade_id"].to_list() == [7]
