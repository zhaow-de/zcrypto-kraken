# The executor's quote-silence revoke measures the pair's feed, not its touch
Branch `feat/00178-quote-liveness`, cut from `develop` at `bb1d2b458`, delivers the owner's ruling of 2026-12-13, option 1 (*The owner's word*). Its plan is `docs/plans/00178-quote-liveness.md`, reviewed by `zcrypto-plan-review` before its first task. The engine image's build, its rollout through `zcrypto-rollout-image` and the engine's converge inside the inter-cycle gap, after the candidate image's own `zcrypto engine preflight`, are the owner's steps after the merge; this spec names them and its plan does not run them. A bare `:<line>` cites the file the nearest citation before it in its paragraph names, and `cli/engine/executor.py` where none does.
## Goal
While an intent is in flight the executor holds its pair's order book at depth 100 beside its quotes, and every message of either stamps a feed clock, `_ActiveIntent.feed_at`; the quote-silence revoke (`_QUOTE_SILENCE`, 30 s, `cli/engine/executor.py:119`) reads that clock where it read `last_quote_at` (`:3158`, `:3204`). A touch that stands still over a live book no longer revokes the resting order — rung 3's 2026-12-13 08Z AVAX/EUR buy, and with it the plan's DOT/EUR leg — and a feed gone silent, quotes and book alike, still revokes it `quote_silence` on the first tick past 30 s. Each end of an intent the executor journals, but a fill or a carry, is also one line in the engine's log, naming the intent, its pair, the outcome and its reasons, at INFO for a rest-mode pass and at WARNING otherwise (D10). The touch, the reprice ladder, the time box, `_QUOTE_WAIT` and the reason's spelling are unchanged.
## The owner's word
The options the coordinator put to the owner on 2026-12-13, as sent, as the main checkout's `.local/gonogo/spec00178/s178-asks.md` records them:
> 1. **Measure the feed, not the top of the book (my pick).** Count any book message for that pair as proof the quote is fresh, and keep 30 s for a feed that has actually died. This keeps the guard's purpose and fits the 15-minute time box.
> 2. **Raise the 30 s limit.** It's one constant, but any value is a guess: the longest still stretch in those 110 minutes was 58 s. It also leaves an order resting longer on a feed that really has died.
> 3. **Leave it.** It's safe, but the book keeps lagging its targets.

The owner's ruling, 2026-12-13 (the coordinator's first clock read after it, 10:46:09Z):
> Take Option 1 for the fix
## The measured basis
Every reading below was run 2026-12-13 with the command beside it; the capture replays run from the main checkout, which holds `.local/`, and the loopback runs on the installed wheel.
- **The incident**, the coordinator's host reads, recorded in the main checkout's `.local/gonogo/spec00178/s178-evidence.md`: the exec record `/var/lib/zcrypto-engine/journal/2026-12-13/exec-08.json` on `zcrypto`, `level full`, plan `r3-20261213-08` `accepted`; intent 0, AVAX/EUR buy 4.67 EUR, `revoked ['quote_silence'] filled 0.0`; intent 1, DOT/EUR buy 4.11 EUR, `refused ['not run -- intent 0 was revoked mid-flight']`. The order `O-20261213-080144-001-000-2`, GTC post-only limit buy 0.86035372 @ 5.428: `OrderInitialized` 08:01:44.276193, `OrderAccepted` 08:01:44.312573, `OrderPendingCancel` 08:02:29.190188, `OrderCanceled` 08:02:29.222225. The engine's log (`.local/gonogo/spec00178/engine-log-08z.txt`): `Subscribed AVAX/EUR.KRAKEN quotes` at 08:01:44.245327155Z (line 5), `Unsubscribed AVAX/EUR.KRAKEN quotes` at 08:02:29.224999976Z (line 16), no reconnect line between. Grafana's `zcrypto_capture_seconds_since_last_book_message{pair="AVAX/EUR"}` over 08:01:50–08:02:30Z: 0.247914 s on `zcrypto`, 0.401225 s on `zcrypto-red`.
- **The touch stood still while the book spoke.** `uv run python -I .local/gonogo/spec00178/capture/bbo.py 2026-12-13T08:01:44Z 2026-12-13T08:02:30Z .local/gonogo/spec00178/capture/avax-eur-20261213-07.parquet .local/gonogo/spec00178/capture/avax-eur-20261213-08.parquet --trades .local/gonogo/spec00178/capture/avax-eur-trades-20261213-08.parquet`, re-run 2026-12-13, prints `touch changes inside 08:01:44-08:02:30: 20`, the touch moving to `bid 5.429` at `08:01:53.891494` and `bid 5.43` at `08:01:54.280714`, the last change `08:01:55.361906 bid 5.43 x 858.1212  ask 5.432 x 1266.1338`, `longest touch-unchanged stretch in window: 34.6 s from 08:01:55.361906 to 08:02:30.000000` and `trades inside the window: 0`. Over the order's resting span the capture, which subscribes the book at depth 100 (`infra/ansible/group_vars/capture_host/vars.yml:1`, `cli/capture/ws_client.py:23`), received a book message every few seconds: the program below printed `book messages inside 08:01:44.312573-08:02:29.190188: 289; longest stretch without one 2.2 s from 08:02:17.533813`.
```bash
uv run python -I - 2026-12-13T08:01:44.312573Z 2026-12-13T08:02:29.190188Z .local/gonogo/spec00178/capture/avax-eur-20261213-08.parquet <<'EOF'
"""The book messages a depth-100 subscriber received inside a window, and the longest stretch between two of them.

usage: window.py <start ISO> <end ISO> <book parquet>
"""

import sys
from datetime import datetime

import polars as pl

w0, w1 = (datetime.fromisoformat(a.replace("Z", "+00:00")) for a in sys.argv[1:3])
stamps = pl.read_parquet(sys.argv[3]).select("ts").unique().sort("ts")["ts"]
inside = stamps.filter((stamps >= w0) & (stamps <= w1))
edges = pl.concat([pl.Series([w0], dtype=stamps.dtype), inside, pl.Series([w1], dtype=stamps.dtype)])
gaps = edges.diff().drop_nulls().dt.total_microseconds() / 1e6
worst = int(gaps.arg_max())
print(
    f"book messages inside {w0:%H:%M:%S.%f}-{w1:%H:%M:%S.%f}: {inside.len()}; "
    f"longest stretch without one {gaps[worst]:.1f} s from {edges[worst]:%H:%M:%S.%f}"
)
EOF
```
- **A depth-100 book never went 10 s without a message in five capture-hours of the two thinnest pairs.** One capture message carries every row of one `ts`, so the distinct stamps are the messages a depth-100 subscriber received. The program below printed `avax-eur-20261213-07.parquet: 27393 messages over 60.0 min; longest gap 4.9 s after 07:09:41.139093; gaps over 10 s: 0, over 30 s: 0`, `avax-eur-20261213-08.parquet: 28981 messages over 60.0 min; longest gap 4.9 s after 08:46:42.135331; gaps over 10 s: 0, over 30 s: 0`, `avax-eur-20261212-10.parquet: 22465 messages over 60.0 min; longest gap 4.9 s after 10:55:34.139138; gaps over 10 s: 0, over 30 s: 0`, `avax-eur-20261212-20.parquet: 22718 messages over 60.0 min; longest gap 9.9 s after 20:38:24.101991; gaps over 10 s: 0, over 30 s: 0` and `dot-eur-20261212-11.parquet: 25105 messages over 60.0 min; longest gap 4.8 s after 11:53:30.138831; gaps over 10 s: 0, over 30 s: 0`. The hours are the coordinator's choice, the smallest finalized book files of 12-12 and 12-13 on `zcrypto-red`, AVAX/EUR the thinnest pair and DOT/EUR the next (`s178-evidence.md`).
```bash
uv run python -I - .local/gonogo/spec00178/capture/avax-eur-20261213-07.parquet .local/gonogo/spec00178/capture/avax-eur-20261213-08.parquet .local/gonogo/spec00178/capture/avax-eur-20261212-10.parquet .local/gonogo/spec00178/capture/avax-eur-20261212-20.parquet .local/gonogo/spec00178/capture/dot-eur-20261212-11.parquet <<'EOF'
"""The longest stretch between two consecutive book messages in each capture file, read whole."""

import sys

import polars as pl

for path in sys.argv[1:]:
    stamps = pl.read_parquet(path).select("ts").unique().sort("ts")["ts"]
    gaps = stamps.diff().drop_nulls().dt.total_microseconds() / 1e6
    worst = int(gaps.arg_max())
    span = (stamps[-1] - stamps[0]).total_seconds()
    print(
        f"{path.rsplit('/', 1)[-1]}: {stamps.len()} messages over {span / 60:.1f} min; "
        f"longest gap {gaps[worst]:.1f} s after {stamps[worst]:%H:%M:%S.%f}; gaps over 10 s: {int((gaps > 10).sum())}, "
        f"over 30 s: {int((gaps > 30).sum())}"
    )
EOF
```
- **How long the top N levels stay quiet**, the coordinator's table re-run: `uv run python -I .local/gonogo/spec00178/capture/depth-quiet.py <files>` (an update-only replay, the top-N membership approximate where a level was never touched) prints, for AVAX/EUR 12-13 07–08 together, `top   1 levels: longest quiet 58.0 s at 08:00:27; stretches over 30 s: 9 in 110 min`, `top  10 levels: longest quiet 38.2 s at 08:43:24; stretches over 30 s: 2 in 110 min`, `top  25 levels: longest quiet 22.1 s at 07:37:16; stretches over 30 s: 0 in 110 min`, `top 100 levels: longest quiet 4.9 s at 08:46:42; stretches over 30 s: 0 in 110 min`; for AVAX/EUR 12-12 10, `top  25 levels: longest quiet 31.9 s at 10:39:31; stretches over 30 s: 1 in 50 min` and `top 100 levels: longest quiet 4.9 s at 10:55:34`; for AVAX/EUR 12-12 20, `top  10 levels: longest quiet 48.4 s at 20:34:35; stretches over 30 s: 1 in 50 min`, `top  25 levels: longest quiet 21.0 s at 20:34:45` and `top 100 levels: longest quiet 9.9 s at 20:38:24`; for DOT/EUR 12-12 11, `top  25 levels: longest quiet 23.7 s at 11:52:36` and `top 100 levels: longest quiet 4.8 s at 11:53:30`.
- **The wheel.** `uv run python -W ignore -c 'import nautilus_trader, sys; print(nautilus_trader.__version__, sys.version.split()[0])'` prints `2.0.0rc11.dev20261201 3.15.2`. Its upstream commit is `0bc0c210c0f581e79ceedd51b76b64004f85db27`, found in `docs/reference/adapter-verification/2.0.0rc11.dev20261201.md:9` (the nightly tip that carried the build run of the wheel's date) and confirmed by `gh api repos/nautechsystems/nautilus_trader/commits/0bc0c210c0f581e79ceedd51b76b64004f85db27`, `2026-12-01T12:26:07Z Fix Bybit option order updates and reconciliation`. The strategy's book surface, read by `inspect.signature` off `nautilus_trader.trading.Strategy`: `subscribe_book_deltas (self, /, instrument_id, book_type, depth=None, client_id=None, managed=False, params=None)`, `unsubscribe_book_deltas (self, /, instrument_id, client_id=None, params=None)`, `on_book_deltas (self, /, deltas)`; `BookType` offers `L1_MBP`, `L2_MBP`, `L3_MBO`.
- **Upstream source at `0bc0c210c0`**, each file read through `gh api repos/nautechsystems/nautilus_trader/contents/<path>?ref=0bc0c210c0f581e79ceedd51b76b64004f85db27`: `crates/adapters/kraken/src/websocket/spot_v2/client.rs:1689-1712`, `subscribe_quotes` "Uses the Ticker channel with `event_trigger: "bbo"` for updates only on best bid/offer changes"; `crates/adapters/kraken/src/data/spot.rs:713-733`, every ticker message becomes a `QuoteTick`, with no comparison against the last one; `:757-794`, every book message's deltas are published as one `OrderBookDeltas` (`:778`, only when there are some); `crates/adapters/kraken/src/websocket/spot_v2/level_2.rs:536-539`, an update whose deltas are empty yields none, and `:470-482`, a book the adapter finds invalid — a checksum mismatch among them — yields none and requests a recovery; `crates/adapters/kraken/src/data/spot.rs:1081-1089`, a depth outside `10 | 25 | 100 | 500 | 1000` logs `Invalid depth {d_val} for Kraken Spot, valid: 10, 25, 100, 500, 1000` and returns `Ok(())`, subscribing nothing; `client.rs:1023`, no depth is `depth.unwrap_or(10)`; `crates/live/src/book/mod.rs:56`, `DEFAULT_BOOK_SNAPSHOT_TIMEOUT_SECS: u64 = 10`, the wait for an initial, post-reconnect or recovery snapshot; `crates/adapters/kraken/src/websocket/spot_v2/handler.rs:343-349`, a short `{"channel":"...heartbeat...` frame is dropped in the handler's pre-filter, `log::trace!("Received heartbeat"); return None;`, before anything reaches the data client.
- **What the wheel sends Kraken and hands a strategy back, run on a loopback venue.** A real `LiveNode` with the Kraken data client pointed at a 127.0.0.1 HTTP and WebSocket peer, a `Strategy` subscribing quotes and the book on start and unsubscribing both later: the script below, run 2026-12-13 as `timeout 60 uv run python -I - <mode> <depth|none> <window_s> <unsub_at_s> < <the script>`, each run rc 0. In what it printed, `<-` is a frame the peer received, at seconds from the script's start, and `cb` a strategy callback. `snapshot 100 9 5`: `0.117 <- {"method":"subscribe","params":{"channel":"ticker","symbol":["BTC/USD"],"event_trigger":"bbo"},"req_id":1}`, `0.117 <- {"method":"subscribe","params":{"channel":"book","symbol":["BTC/USD"],"depth":100},"req_id":2}`, `5.117 <- {"method":"unsubscribe","params":{"channel":"ticker","symbol":["BTC/USD"],"event_trigger":"bbo"},"req_id":3}`, `5.118 <- {"method":"unsubscribe","params":{"channel":"book","symbol":["BTC/USD"],"depth":100},"req_id":4}`; `cb 0.117 on_quote BTC/USD.KRAKEN bid=100.0 ask=100.1` off the ticker's snapshot frame, `cb 0.117 on_book_deltas OrderBookDeltas BTC/USD.KRAKEN n=5 snapshot=True`, then one `on_book_deltas … n=1 snapshot=False` per update frame, at 1.119, 2.120, 3.122 and 4.123. `snapshot none 4 3`, `snapshot 25 4 3` and `snapshot 1000 4 3`: the book subscribe carries `"depth":10`, `"depth":25` and `"depth":1000`, and its unsubscribe the same depth. `snapshot 30 4 3`: `[WARN] P-001.nautilus_kraken::data::spot: Invalid depth 30 for Kraken Spot, valid: 10, 25, 100, 500, 1000`, no book frame sent and no `on_book_deltas`, the quote's `on_quote` arriving as at a valid depth. `nosnapshot 100 40 35`: past the subscribe at 0.102, the client sends `unsubscribe` and `{"method":"subscribe","params":{"channel":"book","symbol":["BTC/USD"],"snapshot":true,"depth":100},…}` at 10.111, 20.111 and 31.817, and no `on_book_deltas` comes. `emptysnapshot 100 26 24`: `cb 0.159 on_book_deltas OrderBookDeltas BTC/USD.KRAKEN n=1 snapshot=True`, and no frame from the client between the subscribe at 0.159 and the unsubscribe at 24.158. `drop 100 9 8`: the peer closes at 3.174, `Reconnect succeeded` and `WebSocket reconnected, resubscribing` are logged, the ticker (`"event_trigger":"bbo"`) and book (`"depth":100`) subscribes are replayed at 3.378, and `cb 3.378 on_quote`, `cb 3.378 on_book_deltas … n=5 snapshot=True` and one update a second follow. `snapshot 100 10 3`, with `_later` renamed `_release` and a new `_later` subscribing both again and setting a 3 s alert to `_release` — a later intent on a pair whose subscriptions `on_timer`'s catch-all left standing: no frame for the second subscribes, the library logging `[WARN] P-001.nautilus_common::actor::data_actor: Actor Probe-000 attempted duplicate quote subscription to 'data.quotes.KRAKEN.BTC/USD'` and `… attempted duplicate deltas subscription to 'data.book.deltas.KRAKEN.BTC/USD'`, no `on_quote` after them, and the one release's ticker and book `unsubscribe` frames at 6.109.
```python
"""What the pinned wheel's Kraken spot data client sends for a quote and a book subscription, and what it hands a
Python Strategy back, against a loopback HTTP + WebSocket venue on 127.0.0.1.

usage: book_probe.py <mode> <depth|none> <window_s> <unsub_at_s>
  mode  snapshot       -- the peer answers a book subscribe, sends a snapshot, then one update a second
        nosnapshot     -- the peer answers a book subscribe and sends nothing (the harness WsPeer's shape before Task 3)
        emptysnapshot  -- the peer answers a book subscribe with an empty snapshot, then nothing
        drop           -- as snapshot, and the peer closes the first connection 3 s in
        nobook         -- the strategy subscribes quotes only
  The peer answers a ticker subscribe with one snapshot frame, then nothing; the strategy unsubscribes both at unsub_at_s.
"""

import asyncio
import json
import os
import socketserver
import sys
import threading
import time
import http.server
from datetime import timedelta

import websockets

MODE, DEPTH_ARG, WINDOW, UNSUB_AT = sys.argv[1], sys.argv[2], float(sys.argv[3]), float(sys.argv[4])
DEPTH = None if DEPTH_ARG == "none" else int(DEPTH_ARG)
T0 = time.time()
ONE_PAIR = {
    "XXBTZUSD": {
        "aclass_base": "currency", "aclass_quote": "currency", "altname": "XBTUSD",
        "base": "XXBT", "quote": "ZUSD", "cost_decimals": 5, "costmin": "0.5",
        "execution_venue": "international", "fee_volume_currency": "ZUSD",
        "fees": [[0, 0.4], [10000, 0.35]], "fees_maker": [[0, 0.25], [10000, 0.2]],
        "leverage_buy": [2, 3, 4, 5], "leverage_sell": [2, 3, 4, 5],
        "lot": "unit", "lot_decimals": 8, "lot_multiplier": 1,
        "margin_call": 80, "margin_stop": 40, "ordermin": "0.00005",
        "pair_decimals": 1, "status": "online", "tick_size": "0.1", "wsname": "XBT/USD",
    }
}
RECEIVED: list[str] = []
DROPPED: list[int] = []
CALLBACKS: list[str] = []


def stamp() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S.000000Z", time.gmtime())


def rel() -> str:
    return f"{time.time() - T0:7.3f}"


class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = json.dumps({"error": [], "result": ONE_PAIR}).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *a):
        pass


http_srv = socketserver.TCPServer(("127.0.0.1", 0), H)
HTTP_PORT = http_srv.server_address[1]
threading.Thread(target=http_srv.serve_forever, daemon=True).start()

WS_PORT = None
ready = threading.Event()


def serve_ws():
    async def handler(conn):
        updates = {"on": False}

        async def pump(symbol):
            price = 100.0
            while updates["on"]:
                await asyncio.sleep(1.0)
                if not updates["on"]:
                    break
                price += 0.1
                frame = {"channel": "book", "type": "update", "data": [
                    {"symbol": symbol, "bids": [{"price": 99.0, "qty": round(price, 1)}], "asks": [], "timestamp": stamp()}]}
                await conn.send(json.dumps(frame))

        if MODE == "drop" and not DROPPED:
            DROPPED.append(1)

            async def cut():
                await asyncio.sleep(3.0)
                RECEIVED.append(f"{rel()} -- the peer closes the connection")
                updates["on"] = False
                await conn.close()

            asyncio.ensure_future(cut())
        async for raw in conn:
            message = json.loads(raw)
            method = message.get("method")
            if method == "ping":
                await conn.send(json.dumps({"method": "pong", "req_id": message.get("req_id"), "time_in": stamp(), "time_out": stamp()}))
                continue
            RECEIVED.append(f"{rel()} <- {raw}")
            params = message.get("params") or {}
            channel = params.get("channel")
            symbol = (params.get("symbol") or ["XBT/USD"])[0]
            if method in ("subscribe", "unsubscribe"):
                await conn.send(json.dumps({"method": method, "req_id": message.get("req_id"), "success": True,
                                            "result": {"channel": channel, "symbol": symbol}, "time_in": stamp(), "time_out": stamp()}))
            if method == "subscribe" and channel == "ticker":
                await conn.send(json.dumps({"channel": "ticker", "type": "snapshot", "data": [{
                    "symbol": symbol, "bid": 100.0, "bid_qty": 1.0, "ask": 100.1, "ask_qty": 1.0, "last": 100.0,
                    "volume": 1.0, "vwap": 100.0, "low": 99.0, "high": 101.0, "change": 0.0, "change_pct": 0.0,
                    "timestamp": stamp()}]}))
            if method == "subscribe" and channel == "book" and MODE == "emptysnapshot":
                await conn.send(json.dumps({"channel": "book", "type": "snapshot", "data": [{
                    "symbol": symbol, "bids": [], "asks": [], "timestamp": stamp()}]}))
            if method == "subscribe" and channel == "book" and MODE in ("snapshot", "drop"):
                await conn.send(json.dumps({"channel": "book", "type": "snapshot", "data": [{
                    "symbol": symbol, "bids": [{"price": 100.0, "qty": 1.0}, {"price": 99.0, "qty": 2.0}],
                    "asks": [{"price": 100.1, "qty": 1.0}, {"price": 100.2, "qty": 2.0}], "timestamp": stamp()}]}))
                if not updates["on"]:
                    updates["on"] = True
                    asyncio.ensure_future(pump(symbol))
            if method == "unsubscribe" and channel == "book":
                updates["on"] = False

    async def main():
        global WS_PORT
        async with websockets.serve(handler, "127.0.0.1", 0) as s:
            WS_PORT = s.sockets[0].getsockname()[1]
            ready.set()
            await asyncio.Future()

    asyncio.run(main())


threading.Thread(target=serve_ws, daemon=True).start()
ready.wait(10)

from nautilus_trader.adapters.kraken import (  # noqa: E402
    KRAKEN, KrakenDataClientConfig, KrakenDataClientFactory, KrakenEnvironment, KrakenProductType)
from nautilus_trader.common import Environment, LogLevel  # noqa: E402
from nautilus_trader.config import LoggerConfig  # noqa: E402
from nautilus_trader.live import LiveNode  # noqa: E402
from nautilus_trader.model import BookType, InstrumentId, TraderId  # noqa: E402
from nautilus_trader.trading import Strategy  # noqa: E402

IID = InstrumentId.from_str("BTC/USD.KRAKEN")


class Probe(Strategy):
    def on_start(self):
        CALLBACKS.append(f"{rel()} on_start")
        self.subscribe_quotes(IID)
        if MODE != "nobook":
            self.subscribe_book_deltas(IID, BookType.L2_MBP, depth=DEPTH)
        self.clock.set_time_alert("probe-unsub", self.clock.utc_now() + timedelta(seconds=UNSUB_AT), self._later)

    def _later(self, event):
        CALLBACKS.append(f"{rel()} unsubscribe")
        self.unsubscribe_quotes(IID)
        if MODE != "nobook":
            self.unsubscribe_book_deltas(IID)

    def on_quote(self, quote):
        CALLBACKS.append(f"{rel()} on_quote {quote.instrument_id} bid={quote.bid_price} ask={quote.ask_price}")

    def on_book_deltas(self, deltas):
        CALLBACKS.append(
            f"{rel()} on_book_deltas {type(deltas).__name__} {deltas.instrument_id} n={len(deltas.deltas)} snapshot={deltas.is_snapshot}"
        )


ws = "ws://127.0.0.1:%d" % WS_PORT
node = (
    LiveNode.builder(name="p", trader_id=TraderId("P-001"), environment=Environment.LIVE)
    .with_logging(LoggerConfig(stdout_level=LogLevel.INFO))
    .with_timeout_connection_secs(15)
    .add_data_client(name=KRAKEN, factory=KrakenDataClientFactory(), config=KrakenDataClientConfig(
        product_type=KrakenProductType.SPOT, environment=KrakenEnvironment.LIVE,
        base_url="http://127.0.0.1:%d" % HTTP_PORT, ws_public_url=ws, ws_private_url=ws, ws_l3_url=ws,
        ws_idle_timeout_ms=0, timeout_secs=5))
    .build()
)
node.add_strategy(Probe())


def stopper():
    time.sleep(WINDOW)
    out = {"mode": MODE, "depth": DEPTH_ARG, "received": RECEIVED, "callbacks": CALLBACKS}
    sys.__stdout__.write("PROBE-RESULT " + json.dumps(out) + "\n")
    sys.__stdout__.flush()
    os._exit(0)


threading.Thread(target=stopper, daemon=True).start()
try:
    node.run()
except BaseException as exc:
    sys.__stdout__.write("RAISED %s: %s\n" % (type(exc).__name__, exc))
    sys.__stdout__.flush()
os._exit(0)
```
- **The first quote is the subscription's snapshot, not a touch change.** The ticker subscribe carries no `snapshot` field (the frames above). In the incident the engine logged `Subscribed AVAX/EUR.KRAKEN quotes` at 08:01:44.245327 and its first order `OrderInitialized` at 08:01:44.276081 (`engine-log-08z.txt:5`, `:6`), 31 ms later, while the touch replay above lists no touch change between 08:01:44.049252 and 08:01:44.303043. `docs/open-topics/archive/T0155-engine-data-socket-reconnects-every-14s-when-idle.md:92` and `docs/specs/00101-idle-data-socket-design.md:89` record the per-intent subscribe-to-first-quote latency as 2.3–2.8 s.
- **The executor today** (`cli/engine/executor.py` at `bb1d2b458`): `on_quote` stamps `last_quote_at` only for a tick carrying both a usable bid and ask (`:3343-3349`), and only quotes reach the executor (`cli/engine/node.py:332-334`); the revoke reads `last_quote_at` while a reprice waits (`cli/engine/executor.py:3158`) and while an order rests (`:3204`). A reprice is entered only from the venue's post-only rejection (`:4789`) and its accept-then-cancel (`:4838`); a quote reprices only an intent already in `awaiting_reprice` (`:3353`). The tick is `_TICK_SECONDS = 5.0` (`:113`): the last touch change at 08:01:55.36 plus 30 s is 08:02:25.36, and the revoke came on the tick at 08:02:29.19.
- **The restart harness's data peer** (`tests/kraken_loopback.py:371-412`) answers a `subscribe` with its acknowledgement and sends nothing more on the data socket; `tests/test_cache_restart.py:294-301` fails a phase whose peers sent a frame stamped after the child's `stopped_at`, which `tests/cache_restart_child.py:322` stamps before the node's stop. A detached tree at `bb1d2b458`, the branch's cut, took this plan's Tasks 1 to 3 as three commits, one per task, each its task's `Replace in` fences exactly, and ran the file whole, `ZCRYPTO_RERUN_SLOW=1 uv run pytest tests/test_cache_restart.py -n 4 -m "not retired" -q -p no:cacheprovider --basetemp=.tmp/implementer/pt`. Five files in the main checkout's `.local/gonogo/spec00178/harness-run/` keep the tree and the run: `git-log.txt` and `git-diff-stat.txt`, the tree's `git log --oneline bb1d2b458..HEAD` and `git diff --stat bb1d2b458..HEAD`; `pytest.txt`, the run's output; and `phase1.log` and `phase1.json`, `test_a_resting_order_and_a_margin_position_are_restored_across_a_restart`'s first phase. `git-log.txt` lists three commits, newest first: `feat(engine): the strategy forwards its pair's book to the executor`, `fix(engine): the quote-silence revoke reads the pair's feed, its book subscribed beside its quotes` and `test(engine): the loopback data peer answers a book subscribe with an empty snapshot`; `git-diff-stat.txt` ends `10 files changed, 263 insertions(+), 28 deletions(-)`. `pytest.txt` ends `34 passed, 120 warnings in 384.28s (0:06:24)`. `grep -n 'order book deltas\|Stopping trader\|Disconnecting clients\|data::spot: Disconnected' .local/gonogo/spec00178/harness-run/phase1.log` prints `Subscribed SOL/EUR.KRAKEN order book deltas` at 14:26:38.024233681Z as the intent started (line 128), `Stopping trader...` at 14:26:47.092925317Z (line 140), `Disconnecting clients...` at 14:26:47.094042234Z (line 150) and `nautilus_kraken::data::spot: Disconnected: client_id=KRAKEN` at 14:26:47.204952038Z (line 151); the child's `stopped_at` in `phase1.json` is `1797172006.9878256` (14:26:46.987826), so the data client disconnected 0.217 s after it, the book 9.18 s old, short of the adapter's first 10 s re-subscribe.
## Operating model
From `_start_intent`'s subscribe to the intent's end — `_finish_active`, `_trip_kill` or `_drop_remainder_after_ambiguity`, the three places the quotes are released today — the engine holds two subscriptions for the intent's pair on the data client's one public socket: the ticker on its `bbo` trigger, and the book at depth 100, `managed=False`, so the library builds no book of it. An intent has one more end, `on_timer`'s catch-all (`cli/engine/executor.py:1578-1584`), which drops the plan and the intent and releases nothing — the quotes today, both subscriptions after this change — so they stand until restart or until a later intent on that pair releases them: that intent's subscribes are duplicates the library warns on and sends no frame for, so its first quote waits for a touch change, and its release removes both (measured; D5); the four ends are the lines `git grep -n 'self._active = None' -- cli/engine/executor.py` prints, `_halt_plan`'s (`:5495`) reached only from the three that release, after their release. Each book frame reaches `ShadowStrategy.on_book_deltas` as one `OrderBookDeltas` and through it `ProbeExecutor.on_book_deltas`, which stamps `feed_at` when the deltas are the active pair's and does nothing else; each stored quote stamps `last_quote_at` and `feed_at` together. The 5-s tick revokes when `now - feed_at` exceeds 30 s, in the same two places and the same order of checks as today. One intent runs at a time, so, but for what the catch-all leaves standing, the engine holds at most one book subscription; on the two thinnest pairs a depth-100 book sent 22465 to 28981 messages an hour in the capture-hours read (*The measured basis*), and the handler is an attribute read, a string compare and a clock read.
Between intents, but for what the catch-all leaves standing, nothing is subscribed on the data socket, as `cli/engine/node.py:521-536` states it: the book is released with the quotes, so `ws_idle_timeout_ms=0` stays right and spec `00101` D5's standing-subscription trigger is not met; `T0155` is not reopened. A reconnect replays both subscriptions (measured), and the feed clock ages only from the drop to the replay's first message, which revokes nothing inside 30 s. The adapter publishes a book's updates only after its snapshot, an update before one requesting a recovery (`level_2.rs:435-441`), and re-subscribes with `"snapshot":true` every 10 s while none comes (measured), so a snapshot the venue sends only on the adapter's retry costs the book's share of the clock one 10 s wait, inside the 30 s bound, and a venue that never sends one leaves the clock to the quotes, as today. The feed clock lives in the process: a restart forgets it with the intent, and the startup pass reads none, its one change D10's line.
A dead feed revokes as before, from a later point: drill F2's cut (`infra/runbooks/drills-order-path.md`) stops quotes and book together, so the revoke comes 30 s after the last message before the cut — about 30 s after the cut itself, where today it came 30 s after the last touch change, which can precede the cut. The account-wide stale-socket watchdog and the gate's venue re-read are unchanged and still run ahead of it in each tick.
After the merge, in order, the owner's: the engine image built from the merged tree, rolled through `zcrypto-rollout-image`, the engine converged by the owner's `converge.sh` line inside the inter-cycle gap, the role running the candidate's own `zcrypto engine preflight` first. Until the engine runs that image, a still touch over a live book revokes as it did on 2026-12-13.
A premise about the engine host this spec could not read is the coordinator's, read-only, before the plan's review closes:
`HOST` — the wheel the running engine imports, the one whose adapter *The measured basis* reads (expected `2.0.0rc11.dev20261201`; another value sends the loopback readings back to be re-run on that wheel):
```
infra/scripts/host-run.sh zcrypto <<'EOF'
sudo docker exec zcrypto-engine /app/.venv/bin/python -c 'import nautilus_trader; print(nautilus_trader.__version__)'
EOF
```
`infra/scripts/host-run.sh --judge zcrypto` admitted the block, rc 0.
`HOST` — context, not a premise: how many exec records the engine's journal holds, and which carry an intent revoked `quote_silence`, each a candidate for the still-touch shape of 2026-12-13:
```
infra/scripts/host-run.sh zcrypto <<'EOF'
sudo find /var/lib/zcrypto-engine/journal -name 'exec-*.json' | wc -l
sudo grep -rl --include='exec-*.json' quote_silence /var/lib/zcrypto-engine/journal | sort
EOF
```
`infra/scripts/host-run.sh --judge zcrypto` admitted the block, rc 0.
## Decisions
**D1. The liveness source is the active pair's L2 book, subscribed beside its quotes; every message of it, and every stored quote, stamps `_ActiveIntent.feed_at`, and both revoke checks read `feed_at`.** `ProbeExecutor.on_book_deltas(deltas)` stamps `feed_at` when `str(deltas.instrument_id)` is the active intent's and returns; `on_quote` stamps `last_quote_at` and `feed_at` from one clock read. `last_quote_at` stays, the touch's own age, which `tests/test_engine_node.py:880-926` reads and which tells a still touch from a dead feed in the intent's state.
- Reason: the owner's option 1 counts "any book message for that pair", and the book is the per-pair stream the wheel hands a strategy: every Kraken book frame is published as one `OrderBookDeltas` (`spot.rs:757-794`). Over the incident's resting span the book spoke 289 times, never 2.3 s apart, while the touch stood still 34.6 s (*The measured basis*). The other sources fail the pair test or the wheel: Kraken's heartbeat proves the socket and is dropped in the adapter's handler before anything reaches Python (`handler.rs:343-349`); the wheel offers a strategy no raw per-message clock, `on_socket_state` reporting only a socket's up and down; trades are not a pulse, none printed in the incident's 46 s.
- Failure mode: a frame whose deltas are empty, or one the adapter finds invalid, publishes nothing, the second re-subscribing the book (`level_2.rs:470-482`, `:536-539`); either leaves the clock to the quotes and the remaining frames, and a stretch past 30 s with neither revokes, as a dead feed should. One invalid frame is a checksum mismatch. The engine's data client checks the book's CRC32: `KrakenDataClientConfig(…)` (`cli/engine/node.py:537-541`) leaves `validate_l2_checksum` at its default, which `_data_client_config()` reads `True`; the adapter at `0bc0c210c0`, the installed wheel's upstream commit, hands that flag to each pair's book (`crates/adapters/kraken/src/data/spot.rs:578`, `:591`) and compares a frame's checksum only when the frame carries one (`crates/adapters/kraken/src/websocket/spot_v2/level_2.rs:671`, `let remote = remote.filter(|_| validate)?;`), a snapshot's (`:498`) as an update's (`:552-559`), and on a mismatch logs the WARN `Invalid Kraken Spot L2 book for <instrument id>: Checksum mismatch: local=…, remote=…, bids=…, asks=…` (`:473`, `:611-630`) and publishes nothing for the pair until a recovery snapshot passes the same check. No frame of *The measured basis*' loopback runs carries a checksum, nor does the harness peer's snapshot (D8), so none of them reached that check, and how often a live frame fails it is not read here. Where frames fail it until 30 s pass with neither a published book message nor a quote, the revoke is `quote_silence` over a still touch, as on 2026-12-13; that WARN for the pair before the revoke tells it from a dead feed, and the drill runbook's expected sequence names it for the operator (Task 4).
**D2. The depth is 100, `_BOOK_DEPTH` in `cli/engine/executor.py`, the book type `BookType.L2_MBP`.** The subscribe is `subscribe_book_deltas(instrument_id, BookType.L2_MBP, depth=_BOOK_DEPTH)`; Task 2's lifecycle case asserts those three arguments, and its bind case binds the call against the real `Strategy.subscribe_book_deltas`. `BookType`, imported from `nautilus_trader.model`, joins `PINNED_SYMBOLS` in `tests/test_nautilus_interface_pin.py`, whose coverage case refuses a `nautilus_trader` name imported under `cli/` and not pinned there.
- Reason: the adapter sends Kraken the depth it is given, from the set `10 | 25 | 100 | 500 | 1000` (`spot.rs:1081-1089`, the loopback runs). At depth 100 the longest gap between two book messages over five capture-hours of AVAX/EUR and DOT/EUR, the basket's two thinnest pairs, was 9.9 s, none over 10 s; the top 25 levels went 31.9 s quiet once (AVAX/EUR 12-12 10) and the top 10 levels 48.4 s once (12-12 20), so 100 is the shallowest accepted depth whose book a thin pair changes inside the 30 s bound. It is the depth the capture runs in production (`infra/ansible/group_vars/capture_host/vars.yml:1`), the source of every reading here.
- Failure mode: a depth outside the set is a WARN and no subscription at all (the depth-30 run), which would leave the clock to the quotes and revoke over a still touch as today; the lifecycle case pins 100 and the bind case pins the call's shape against the wheel. A pair thinner than AVAX/EUR, or an hour quieter than those read, whose depth-100 book outlasts 30 s with no quote, revokes `quote_silence`.
**D3. The touch is the quote's: a book message never sets `bid` or `ask`, and repricing and the IOC fallback price from the last quote as today.**
- Reason: the ticker's `bbo` trigger is the venue's own touch, sent on each best bid or offer change (`client.rs:1689-1712`) and turned into a `QuoteTick` every time (`spot.rs:713-733`); `on_quote`'s both-sides-or-neither rule (`cli/engine/executor.py:3343-3348`) stays the one way a price enters. A touch derived from deltas needs a book the library maintains (`managed=True`) — a second price source that can disagree with the ticker, for a defect that was never a stale price but a still one.
- Failure mode: a ticker that lags its own book prices off the lagging touch, as today; the post-only reprice ladder exists for exactly that crossing. A ticker that stops while its pair's book keeps speaking is no longer revoked 30 s after its last quote, as it was until this change (`cli/engine/executor.py:3158`, `:3204`): the book keeps `feed_at` fresh, so the order rests to its time box, `_TIME_BOX` or a `rest-hold`'s `hold_minutes` (`:3307`). A crossing meanwhile reprices it off the last stored quote, or waits for a newer one that never comes (`:3535-3539`), and the box cancels it and, for `execute`, crosses with a limit IOC at the last stored opposite touch (`_fallback`, `:3548-3560`; `_opposite_touch`, `:3383-3385`). Each is a limit order: the post-only reprice cannot take, and the IOC fills nothing at a price worse than that stale touch, so a market gone away from it leaves the leg `unfilled` after `_MAX_IOC_ATTEMPTS` (`:136`) and the plan running on, where the revoke wrote `revoked` and halted the plan. That is the cost of counting a book message as proof the quote is fresh, the owner's option 1.
**D4. `_QUOTE_WAIT` is unchanged: no first quote within 30 s refuses the intent, and the book's first message does not count.**
- Reason: the first quote is the ticker subscription's snapshot, not a touch change — the incident's first order 31 ms after the subscribe with no touch change between (*The measured basis*), the loopback's `on_quote` off the snapshot frame, `T0155`'s 2.3–2.8 s — so a still touch does not delay it, except on a pair whose subscriptions `on_timer`'s catch-all left standing (*Operating model*). The book's first message cannot price an order (D3), so counting it would admit an intent with nothing to price.
- Failure mode: a ticker subscription that stopped answering with a snapshot would refuse intents `no quote within 30s` on a still touch; the journal names that reason, and none has been observed. A later intent on a pair whose subscriptions `on_timer`'s catch-all left standing gets no ticker snapshot (*Operating model*), so on a still touch it is refused the same way, and that refusal's release clears what the catch-all left (D5).
**D5. The book is subscribed and released exactly where the quotes are; each release is guarded on its own; a reconnect replays it and a restart forgets it.** The subscribe is the line after `self._client.subscribe_quotes(instrument_id)` in `_start_intent`, unguarded as that call is; the three releases become one helper, `_unsubscribe_feed(instrument_id)`, which releases the quotes and then the book, each in its own `try` with its own warning, at the three sites (`:4294`, `:5467`, `:5516`). `ProbeExecutor`'s docstring names the two new calls. The client surface's implementations, enumerated by `git grep -n 'subscribe_quotes\|ProbeExecutor(\|_probe_executor_factory' -- cli tests`: production hands the executor the strategy itself (`cli/engine/node.py:681`, `client=strategy`, a real `Strategy`, in the factory `:677` that `:696` builds the node with); `tests/test_engine_node.py:894` and `:940` hand that factory a `types.SimpleNamespace` client and start no intent; a client that starts an intent answers `subscribe_quotes`, and the one test stand-in defining it is `StubClient` (`tests/test_engine_executor.py:449`; `tests/engine_executor_builders.py:156`'s default, `tests/test_engine_metrics.py:1793`), which gains `subscribe_book_deltas(instrument_id, book_type, depth=None)` and `unsubscribe_book_deltas(instrument_id)` recording into `book_subscribed` and `book_unsubscribed`, both named in `test_no_stub_in_this_file_offers_a_name_its_real_nautilus_type_lacks`'s plumbing list; `tests/test_engine_executor_events.py:95`, `:223`, `:241` and `tests/test_engine_node.py:1107` are `Strategy` subclasses subscribing on themselves, the library's own surface, and change nothing. `ShadowStrategy` gains the forwarder `on_book_deltas(deltas)`, the sixth of its executor inputs, inert with no executor wired.
- Reason: one helper is the closed world — no site can release one subscription and keep the other — and a release that raises must not keep the other from running; the quotes' own release already continues past a raise. Reconnect replays both (the `drop` run). `_ActiveIntent` is process memory.
- Failure mode: a raise from `subscribe_book_deltas` after the quotes subscribed reaches `on_timer`'s catch-all, drops the plan and leaves the quote subscription standing until restart or until a later intent on that pair releases it, as a raise from `subscribe_quotes` leaves nothing; the bind case catches the one cause a wheel bump can bring, a renamed or dropped parameter. Any other raise that reaches that catch-all while an intent is in flight ends the intent and releases neither subscription, both standing, where today the quotes' alone does, until restart or until a later intent on that pair releases them; `tests/conftest.py`'s `_the_tick_backstop_never_fires` fails an executor test that reaches it, so no case exercises it.
**D6. The reprice that did not happen on 2026-12-13 is by design, and this change leaves it so.** The touch rose to 5.429 at 08:01:53.89 and 5.43 at 08:01:54.28 while the buy rested at 5.428; the executor reprices only on a crossing (`:4789`, `:4838`), and a touch moving away from a resting post-only is not one.
- Reason: spec `00090` D6 joins the touch post-only and reprices when "the touch moved" through the order — the post-only rejection or the venue's accept-then-cancel — and leaves a resting order to its 15-minute time box, which cancels it and crosses with a price-bounded IOC at the opposite touch. Without the revoke the order would have rested at 5.428 until a fill or its box; Task 2's first case is that path.
- Failure mode: none new; a pursuit reprice is a change to the ladder, outside this ruling.
**D7. The reason keeps its spelling, `quote_silence`, and the constant its name, `_QUOTE_SILENCE`; what they mean widens to 30 s with neither a quote nor a book message for the pair.** The readers, enumerated by `git grep -n -i 'quote.silence\|quote_silence\|QUOTE_SILENCE\|last_quote_at' -- . ':!*vault.yml' ':!*.vault' ':!*.sops.*' ':!*vault-password' ':!*vault-password.*' ':!infra/ansible/files/*_ed25519'`, by kind: `infra/runbooks/drills-order-path.md:331` and `:381` describe the trigger and are corrected, and `:331`'s paragraph gains the checksum WARN an operator reads after a `quote_silence` revoke (D1; Task 4); `:385`, the drill's retire clause, names the constant, which stays; `infra/runbooks/engine-procedures.md:282` names the revoke and stays; the five cases that assert the reason (`tests/test_engine_executor_ladder.py:147`, `:320`, `:616`, `:749`, `tests/test_engine_executor_ladder_cancels.py:976`) feed quotes alone, which stamp `feed_at` as they stamped `last_quote_at`, and pass unchanged; `tests/test_engine_executor.py:630`'s `_Clock` docstring names the clock the revoke reads and is corrected; `tests/test_engine_node.py:920` and `:926` read `last_quote_at`, which stays; the test comments that name the revoke at its tick (`tests/test_engine_executor_external.py:729`, `tests/test_engine_executor_reread.py:90`, `:790`, `:815`, `:839`, `:889`, `tests/test_engine_executor_ladder_cancels.py:617`, `tests/test_engine_executor_ladder.py:164`, `:733`) and `tests/engine_executor_builders.py:487`'s docstring describe cases that feed neither quotes nor book past the bound, or quotes inside it, and stay true; in `cli/engine/executor.py`, `:116-119` and `:1142` gain Task 2's comments beside them, `:3158`, `:3204` and `:3349` are Task 2's change, `:3159` and `:3206` the reason those checks write, unchanged, and `:456` and `:3518` stay true; `docs/reference/data-catalog-full.md:207`, a dataset's caveat that the revoke is not modelled, stays true; every other hit is a record of a past run (`docs/reference/drill-log.md:213`, `docs/reference/rung2-box/days.md:163-171`), an immutable reading (`docs/reference/reading-ledger.jsonl:9`) or a closed spec, plan, topic or decision, and stays. No dashboard, alert rule or metric label carries the reason: the grep finds none under `infra/` beyond the runbooks.
- Reason: the reason still names the same event, a resting order revoked for a feed that stopped updating; a rename would split the journal's series at the image and break the drill's retire clause for no operator gain.
- Failure mode: a reader of an older record takes `quote_silence` for a dead feed where it was a still touch; the records before the converge carry the old trigger, and the second `HOST` read lists them.
**D8. The restart harness's data peer answers a book subscribe with an empty snapshot.** `tests/kraken_loopback.py`'s `WsPeer` sends, after a `book` subscribe's acknowledgement, one `{"channel": "book", "type": "snapshot", "data": [{"symbol": <symbol>, "bids": [], "asks": [], "timestamp": <stamp>}]}` per symbol, logged as the peer logs every frame it sends; its docstring says so. Task 1 lands it before the executor subscribes the book.
- Reason: from Task 2 on every harness intent subscribes the book through the real adapter, which re-subscribes every 10 s while no snapshot comes, each answered with an acknowledgement (*The measured basis*); a phase whose intent rests past 10 s can then have a recovery cycle land between the child's `stopped_at` and the data client's stop, the span the harness run in *The measured basis* reads, and that cycle's acknowledgement fails the phase. An empty snapshot ends the cycle (the `emptysnapshot` run) and gives the executor one book message at the subscribe, which the harness's quote timer makes moot.
- Failure mode: a harness case that wanted the peer silent on a book subscribe; none subscribes a book today (the peer's `book` branch is new).
**D9. The decisions log records the ruling.** One `[00178]` entry at the end of `docs/research/14.phase6-decisions.md`, carrying the three options as sent and `(Decision: 1)` with the owner's ruling, verbatim, from `.local/gonogo/spec00178/s178-asks.md`.
- Reason: the engine's behaviour on its order path is Phase 6's subject, the owner ruled it, and `iteration-closeout` is the form. D2 to D8 and D10 are technical choices under that ruling and are not logged.
- Failure mode: an entry committed with a slot in it; the plan's task refuses that by a count of zero.
**D10. Each terminal the executor journals for an intent, `filled` and `carried` aside, is also one line in the engine's log, `intent <index> of plan <plan id> (<pair>) ended <outcome> <reasons>`, the reasons the list the journal stores: at INFO for the three passes, `rest_cancel_ok`, `rest_hold_expired` and `rest_hold_venue_canceled`, and at WARNING for every other outcome. One module function, `_log_intent_end` in `cli/engine/executor.py`, writes it and holds both sets, and the three writers of an intent's terminal call it ahead of their journal write: `_journal_intent` (`:5422`), the running plan's, `_settle_restored_intent` (`:2619`), a restored row's, and `_settle_pending_intents` (`:1957`), the startup pass's, its pair the one `pending_plan_intents` (`cli/engine/execledger.py:287`) yields beside each pending intent, read from the intent the plan entry journalled; `_refuse_intent`'s own WARNING (`cli/engine/executor.py:5417`), which said as much less the pair, goes.** The outcomes, enumerated by `git grep -n '_journal_intent(\|_finish_active(\|_finish_revoked(\|update_plan_intent(' -- cli/engine/executor.py`, by their writer: `_finish_active` (`:5462`), the routine end of an active intent, writes `refused`, `revoked` (from `_finish_revoked`, `:5482`, alone), `unfilled`, `partial`, `rejected`, `rest_cancel_ok`, `rest_hold_expired`, `rest_hold_venue_canceled` and `filled`, and on `None` leaves the intent to `_submit` (`:1470`), which writes `refused` and `ambiguous`; `_start_intent` (`:3231`) writes `carried` and `already_ledgered`, `_refuse_intent` `refused`, `_strand_ambiguous` (`:3603`), `_on_order_event` on a refused or denied cancel (`:4687`) and `_on_rejected` (`:4771`) `ambiguous`, `_trip_kill` (`:4271`) `revoked`, and `_halt_plan` (`:5488`) `refused` for each intent a revoke, a kill or an ambiguity leaves unrun; `_settle_restored_intent` writes `filled`, or `revoked` naming the row's kind and whether it filled, on the re-read pass (`_reconcile_adopted_rows` under `recancel`, which only `_reread_pass` passes) and on the event path (`_on_external_event` and `_on_detached_event`, from `on_external_order_event` and `on_order_event`); and `_settle_pending_intents` writes `refused` (`not run -- the engine restarted before it ran`), `filled` or `revoked` (`the engine restarted while the intent was in flight`) for each `pending` intent of the window but one that an open row the pass sent no cancel for, or a restored row outside `_answered`, still holds, from `_adopt_resting_orders` alone, the startup pass, which `on_timer` runs only while `self._adopted` is unset. A line of the executor's own already stood beside `carried` (INFO), `already_ledgered`, `_refuse_intent`'s refusal, `_finish_revoked`'s revoke on `no_venue_acknowledgement` (`:3192`) and the startup pass's `revoked` of an intent whose order it cancelled, after the cancel's own line (`:1942`, `:1944`) (WARNING), the three refusals of a raising handler (ERROR), and `_submit`'s ledger refusal, `_trip_kill`'s revoke, `_finish_revoked`'s revoke on the watchdog's `socket_down` (`:1716`) and every `ambiguous` (CRITICAL); each keeps its line, which says why, but `_refuse_intent`. None stood beside the rest: `_finish_revoked`'s revoke on the gate's level or on `quote_silence`, the refusals `_halt_plan` writes after a revoke, `no quote within 30s`, a touch with no usable price, a sizing or resubmission refusal, `_submit`'s gate and kill-backstop refusals, `unfilled`, `partial`, `rejected`, the three rest-mode outcomes, and the startup pass's `refused` and its `revoked` of an order closed while the engine was down. Outside the line: `filled`, whose fills the library logs as its own `OrderFilled` events (line 135 of the harness run's `phase1.log`, *The measured basis*), and `carried`, whose own INFO line (`cli/engine/executor.py:3238`) names it. Each writer takes the line on every path it runs, since an intent's end after a restart, a restored row's or one the startup pass settles, is what an operator looks for in the log.
- Reason: from this change on, a `quote_silence` revoke means the pair's feed died, and the exec record was the one place it was written: from the subscribe to the unsubscribe, lines 4 to 16 of the incident's engine log (*The measured basis*) are the library's alone, and the DOT/EUR intent the revoke left unrun is in no line. `_journal_intent` is where one call covers every outcome of the running plan, its docstring's "every terminal of an intent of the running plan passes through here", where a line per site leaves the next new site without one, and one function holding the format and both sets is what keeps the three writers' lines from drifting apart. A pass is INFO — `rest_cancel_ok` the rest-cancel drill's end, `rest_hold_expired` a hold that "ran its course" and `rest_hold_venue_canceled` "a completed intent, not a fault" (`infra/runbooks/engine-procedures.md:282`) — so an operator filtering the log at WARNING for what went wrong reads no drill pass among the faults; every other end is WARNING, as `_refuse_intent`'s line was. The engine's error-log alert counts `ERROR` and `CRITICAL` alone (`infra/grafana/alerts.yaml:616`), so no line pages.
- Failure mode: an outcome that had a line of its own logs twice, its cause and its outcome. A fourth writer of an intent's terminal writes no line unless it calls `_log_intent_end`; `test_every_read_of_a_rows_txid_or_its_cache_copy_goes_through_the_one_door_and_every_intent_writer_is_listed` refuses one `_INTENT_WRITERS` (`tests/test_engine_executor_one_door.py:612`) does not name, so such a writer is an edit to that table, whose three rows are the three writers that call it. A new outcome that is a pass logs at WARNING until `_PASSED_ENDS` names it. A `pending` intent whose journalled intent names no symbol raises in `pending_plan_intents`, inside the read each settle writer guards with a CRITICAL (`cli/engine/executor.py:1977-1983`, `:2630-2641`), and that call of the writer settles nothing; none exists, since `_journal_plan` (`cli/engine/executor.py:5386`), the one caller of `append_plan_entry` under `cli/`, journals intents only for a plan `parse_plan` returned, and `parse_plan` refuses an intent whose symbol is outside the basket (`cli/engine/probeplan.py:78-80`).
## The owner's asks
None. The ruling settles the direction — the feed, not the touch, and 30 s kept for a dead feed. What remains is measured or technical: the depth (D2) is read from the adapter and the capture, the touch (D3) and `_QUOTE_WAIT` (D4) stay as they are, the lifecycle (D5) follows the quotes', the reprice (D6) is spec `00090`'s design, and the reason's spelling (D7) is unchanged, so nothing that pages changes, and what the operator reads gains one line in the engine's log per end of an intent but a fill or a carry (D10).
## What this change does not do
- It does not change `_QUOTE_SILENCE`, `_QUOTE_WAIT`, `_TIME_BOX`, `_MAX_REPRICES`, the IOC fallback or the order of a tick's checks.
- It does not reprice a resting order when the touch moves away from it (D6), and it does not derive a price from the book (D3).
- It holds no subscription between intents but what the tick's catch-all leaves standing (D5), and does not change `ws_idle_timeout_ms` (spec `00101`, `T0155`).
- It does not rename `quote_silence` or touch the journal's schema, a dashboard, an alert rule or a metric.
- It does not change the capture, the account-wide stale-socket watchdog or the gate's venue re-read.
- It does not build, roll or converge the engine image; those are the owner's steps after the merge.
