"""The two-process restart harness: the engine's own node, restarted against a real `valkey-server`
this file starts, with the venue a loopback the file scripts.

No environment gate, on purpose: a database is not a venue, and a skip on a missing binary would
read as coverage. CI installs the binary from apt (`.github/workflows/test-suite.yml`); a workstation
runs its own, whose version may differ from the fleet's, so a reading a server version could move
is named where it is asserted.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from cli.config import CacheSettings, EngineConfig
from cli.engine.execgate import ARM_FILE, exec_dir
from cli.engine.execledger import exec_record_path, read_exec_record, validate_exec_record
from cli.engine.executor import _GATE_REFRESH
from cli.engine.node import _CACHE_PASSWORD_VAR, _redis_cache_config
from cli.engine.orphans import CURRENCIES, INSTRUMENT_CURRENCY_FIELDS
from cli.engine.probeplan import PLAN_FILENAME
from tests import kraken_loopback as lb

REPO = Path(__file__).resolve().parents[1]
CHILD = Path(__file__).parent / "cache_restart_child.py"
ACL_TEMPLATE = REPO / "infra/ansible/roles/cache/templates/users.acl.j2"
BASKET_FIXTURE = Path(__file__).parent / "fixtures" / "kraken_assetpairs_basket.json"
TWO_KEYS_FIXTURE = Path(__file__).parent / "fixtures" / "kraken_assetpairs_two_keys.json"
INSTALL = "sudo apt-get install -y valkey-server"

PAIR, SYMBOL, INSTRUMENT = "SOLEUR", "SOL/EUR", "SOL/EUR.KRAKEN"
PRICE = 150.0
QTY = 1.0
SOL_QUOTE = (INSTRUMENT, f"{PRICE:.2f}", f"{PRICE + 0.1:.2f}")
ENGINE_USER, ENGINE_PASSWORD = "engine", "engine-harness-password"
ADMIN_USER, ADMIN_PASSWORD = "admin", "admin-harness-password"
# Phase windows: the executor's startup pass runs on its first tick at 5 s and the plan is picked up on
# the same tick; the first quote after that lands at 6 s and the fill frames within a second of the
# submission; phase 2's re-read pass runs on the tick after the pass's cancel. The child's node waits
# nothing for residual events at its stop, so every frame a test scripts lands inside the window:
# `_Node.run` fails a run in which the venue sent anything after the stop.
PHASE1_WINDOW = 14
PHASE2_WINDOW = 20
# A restart's window past the gate's first idle refresh, `_GATE_REFRESH` after the executor's construction:
# where nothing rests, the re-read pass waits for that refresh to read the engine armed.
REREAD_WINDOW = int(_GATE_REFRESH.total_seconds()) + 20
CHILD_TIMEOUT = 150
# How long `_Node.run` waits on a run's scripting threads once its child has exited.
SCRIPT_JOIN = 30


def _valkey_binary() -> str:
    binary = shutil.which("valkey-server")
    if binary is None:
        pytest.fail(f"valkey-server is not on PATH: {INSTALL}")
    return binary


def _engine_acl_rules() -> str:
    """The `engine` user's rules as the cache role renders them, read off the template so the
    harness's server carries the fleet's ACL line."""
    match = re.search(r"^user engine on #\{\{ [^}]+ \}\} (.+)$", ACL_TEMPLATE.read_text(), re.M)
    assert match, "the users.acl template no longer carries the engine line in the shape this reads"
    return match.group(1)


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _resp(port: int, user: str, password: str, *words: str) -> object:
    """One command on a fresh connection, RESP2, the reply decoded."""

    def encode(*items: str) -> bytes:
        return b"*%d\r\n" % len(items) + b"".join(b"$%d\r\n%s\r\n" % (len(w.encode()), w.encode()) for w in items)

    def decode(reader):
        line = reader.readline()
        kind, body = line[:1], line[1:-2]
        if kind == b"+":
            return body.decode()
        if kind == b"-":
            raise RuntimeError(body.decode())
        if kind == b":":
            return int(body)
        if kind == b"$":
            n = int(body)
            return None if n < 0 else reader.read(n + 2)[:-2].decode()
        if kind == b"*":
            n = int(body)
            return None if n < 0 else [decode(reader) for _ in range(n)]
        raise RuntimeError(f"bad reply {line!r}")

    with socket.create_connection(("127.0.0.1", port), timeout=10) as sock:
        reader = sock.makefile("rb")
        sock.sendall(encode("AUTH", user, password))
        assert decode(reader) == "OK"
        sock.sendall(encode(*words))
        return decode(reader)


def _keys(port: int) -> list[str]:
    keys: list[str] = []
    cursor = "0"
    while True:
        cursor, batch = _resp(port, ADMIN_USER, ADMIN_PASSWORD, "SCAN", cursor, "COUNT", "1000")
        keys += batch
        if cursor == "0":
            return sorted(keys)


class _Valkey:
    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True, exist_ok=True)
        self.port = _free_port()
        self.acl = root / "users.acl"
        self.acl.write_text(
            f"user default off\nuser {ADMIN_USER} on >{ADMIN_PASSWORD} ~* &* +@all\n"
            f"user {ENGINE_USER} on >{ENGINE_PASSWORD} {_engine_acl_rules()}\n"
        )
        (root / "data").mkdir(exist_ok=True)
        self.process: subprocess.Popen | None = None
        self.log = root / "valkey.log"

    def start(self) -> None:
        with self.log.open("a") as log:
            self.process = subprocess.Popen(
                [
                    _valkey_binary(), "--port", str(self.port), "--bind", "127.0.0.1", "--dir", str(self.root / "data"),
                    "--save", "", "--appendonly", "no", "--daemonize", "no", "--aclfile", str(self.acl),
                ],
                stdout=log,
                stderr=subprocess.STDOUT,
            )  # fmt: skip
        try:
            for _ in range(100):
                try:
                    if _resp(self.port, ADMIN_USER, ADMIN_PASSWORD, "PING") == "PONG":
                        return
                except OSError:
                    time.sleep(0.1)
            pytest.fail(f"valkey-server did not answer on 127.0.0.1:{self.port}: {self.log.read_text()[-2000:]}")
        except BaseException:
            self.stop()
            raise

    def kill(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.send_signal(signal.SIGKILL)
            self.process.wait(10)

    def stop(self) -> None:
        if self.process is not None and self.process.poll() is None:
            self.process.terminate()
            try:
                self.process.wait(10)
            except subprocess.TimeoutExpired:
                self.process.kill()


# The threads a test starts to script the venue's frames, each beside the execution peer it sends on: `_Node.run`
# joins a run's before it reads what the venue sent, so a thread started past `_script` escapes that read.
_SCRIPTED: list[tuple[lb.WsPeer, threading.Thread]] = []


def _script(exec_: lb.WsPeer, target) -> threading.Thread:
    thread = threading.Thread(target=target, daemon=True)
    _SCRIPTED.append((exec_, thread))
    thread.start()
    return thread


def _sent_at(line: str) -> float | None:
    """A peer's log line's time, when the line is one the peer sent."""
    stamp, _, arrow, _ = line.split(" ", 3)
    return float(stamp) if arrow == "->" else None


class _Node:
    def __init__(self, root: Path, valkey_port: int, *, max_plan_notional_eur: float = 200.0):
        self.root = root
        self.state = root / "state"
        self.journal = self.state / "journal"
        self.store = self.state / "store"
        self.journal.mkdir(parents=True, exist_ok=True)
        self.store.mkdir(parents=True, exist_ok=True)
        exec_dir(self.state).mkdir(parents=True, exist_ok=True)
        (exec_dir(self.state) / ARM_FILE).touch()
        self.valkey_port = valkey_port
        self.max_plan_notional_eur = max_plan_notional_eur
        self.records: list[dict] = []
        self.logs: list[str] = []

    def _drop(self, plan_id: str, intent: dict) -> None:
        plan = {"plan_id": plan_id, "created_at": datetime.now(timezone.utc).isoformat(), "intents": [intent]}
        (exec_dir(self.state) / PLAN_FILENAME).write_text(json.dumps(plan))

    def drop_plan(self, plan_id: str, *, leverage: int | None = 2, notional_eur: float = PRICE * QTY, symbol: str = SYMBOL) -> None:
        intent = {"symbol": symbol, "side": "buy", "action": "open", "mode": "execute", "notional_eur": notional_eur}
        if leverage is not None:
            intent["leverage"] = leverage
        self._drop(plan_id, intent)

    def drop_spot_sell(self, plan_id: str, *, qty: float, symbol: str = SYMBOL) -> None:
        self._drop(plan_id, {"symbol": symbol, "side": "sell", "action": "close", "mode": "execute", "qty": qty})

    def run(
        self,
        phase: int,
        venue: lb.KrakenLoopback,
        data: lb.WsPeer,
        exec_: lb.WsPeer,
        *,
        window: int,
        valkey_port=None,
        quote: tuple[str, str, str] = SOL_QUOTE,
        orphan_scan: bool = True,
        timeout: float = CHILD_TIMEOUT,
    ) -> dict:
        out = self.root / f"phase{phase}.json"
        args = {
            "phase": phase,
            "journal_dir": str(self.journal),
            "store_dir": str(self.store),
            "port": self.valkey_port if valkey_port is None else valkey_port,
            "username": ENGINE_USER,
            "password": ENGINE_PASSWORD,
            "api_key": lb.API_KEY,
            "api_secret": lb.API_SECRET,
            "base_url": venue.base_url,
            "ws_public": data.url,
            "ws_private": exec_.url,
            "instrument": quote[0],
            "bid": quote[1],
            "ask": quote[2],
            "quote_every": 3,
            "window_secs": window,
            "out": str(out),
            "max_plan_notional_eur": self.max_plan_notional_eur,
            "orphan_scan": orphan_scan,
        }
        env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONDONTWRITEBYTECODE": "1", "HOME": str(self.root)}
        answered: list[tuple[float, str]] = []
        answer = venue.answer

        def timed(method, path, query, form):
            try:
                return answer(method, path, query, form)
            finally:
                answered.append((time.time(), path))

        venue.answer = timed
        argv = [sys.executable, str(CHILD), json.dumps(args)]
        started = time.monotonic()
        try:
            result = subprocess.run(argv, capture_output=True, text=True, timeout=timeout, cwd=REPO, env=env)
        finally:
            venue.answer = answer
        scripted = [thread for peer, thread in _SCRIPTED if peer is exec_]
        _SCRIPTED[:] = [(peer, thread) for peer, thread in _SCRIPTED if peer is not exec_]
        log = result.stdout + result.stderr
        (self.root / f"phase{phase}.log").write_text(log)
        self.logs.append(log)
        assert out.exists(), (
            f"phase {phase} wrote no record (exit {result.returncode}, {time.monotonic() - started:.1f} s):\n{log[-4000:]}"
        )
        record = json.loads(out.read_text())
        # Every assertion on `at_end`, and every later phase reading the store, takes the window's stop as where the
        # process ended. The child's node waits nothing for residual events, so a frame or an answer the venue gives
        # after the stop reaches no cache and leaves no trace: a run that sent one fails, its scripting threads joined
        # first, since one still sleeping when the child exits sends after the stop. The cache's orders and positions
        # read again after run() returns catch what was sent before the stop and booked after the `at_end` read.
        if "at_end" in record:
            deadline = time.monotonic() + SCRIPT_JOIN
            for thread in scripted:
                thread.join(max(0.0, deadline - time.monotonic()))
            stopped = record["stopped_at"]
            late = [line[:200] for peer in (data, exec_) for line in peer.log if (_sent_at(line) or 0.0) > stopped]
            late += [f"{at:.3f} answered {path}" for at, path in answered if at > stopped]
            pending = [thread.name for thread in scripted if thread.is_alive()]
            assert not late and not pending, (
                f"phase {phase}: the venue sent after the window's stop at {stopped:.3f}, which the child's node drops -- "
                f"sent {late}, still scripting {pending}"
            )
            assert record["after_run"] == record["at_end"], (
                f"phase {phase}: the cache changed after the window's stop, before run() returned -- at the stop "
                f"{record['at_end']}, after {record['after_run']}"
            )
        record["log"] = log
        record["wall_secs"] = time.monotonic() - started
        self.records.append(record)
        return record

    def rows(self) -> list[dict]:
        rows = []
        for path in sorted(self.journal.glob("*/exec-*.json")):
            doc = read_exec_record(path)
            validate_exec_record(doc)
            rows.extend(doc["submitted"])
        return rows

    def intents(self) -> list[dict]:
        out = []
        for path in sorted(self.journal.glob("*/exec-*.json")):
            for entry in read_exec_record(path)["plans"]:
                out.extend(entry["intents"])
        return out

    def mark_row_reducer(self, client_order_id: str) -> None:
        """Rewrite a row's `order.reduce_only` to True: the ledger's witness that the previous process
        placed this order as a reducer, the one row the startup pass keeps resting."""
        for path in sorted(self.journal.glob("*/exec-*.json")):
            doc = read_exec_record(path)
            for row in doc["submitted"]:
                if row["client_order_id"] == client_order_id:
                    row["order"]["reduce_only"] = True
                    validate_exec_record(doc)
                    path.write_text(json.dumps(doc, indent=2, sort_keys=True))
                    return
        pytest.fail(f"no row for {client_order_id}")


def _script_first_fill(venue: lb.KrakenLoopback, exec_: lb.WsPeer, *, last_qty: float = 0.4, wire: dict, fill: bool = True) -> None:

    def on_add_order(form: dict, txid: str) -> None:
        wire.update(txid=txid, cl_ord_id=form.get("cl_ord_id"), opened_at=time.time())
        venue.open_orders[txid] = dict(
            lb.open_order(PAIR, price=f"{PRICE:.2f}", volume=f"{QTY:.8f}", opentm=wire["opened_at"]), oflags="fciq"
        )

        def frames() -> None:
            time.sleep(0.3)
            if not exec_.subscribed.wait(30):
                return
            exec_.send_execution(lb.exec_new(txid, wire["cl_ord_id"], symbol=SYMBOL, qty=QTY, price=PRICE))
            if not fill:
                return
            time.sleep(0.7)
            wire["filled_at"] = time.time()
            exec_.send_execution(
                lb.exec_trade(
                    txid, wire["cl_ord_id"], symbol=SYMBOL, qty=QTY, price=PRICE, last_qty=last_qty, cum_qty=last_qty,
                    exec_id="TLOOP1-AAAAA-AAAAAA", trade_id=1001,
                )
            )  # fmt: skip
            venue.open_orders[txid].update(vol_exec=f"{last_qty:.8f}", price=f"{PRICE:.5f}", cost=f"{last_qty * PRICE:.5f}")
            venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.trade_row(
                txid, PAIR, vol=f"{last_qty:.8f}", price=f"{PRICE:.2f}", trade_id=1001, time=wire["filled_at"]
            )
            venue.positions["TPOSLP-AAAAA-BBBBBB"] = dict(
                lb.margin_position(PAIR, volume=f"{last_qty:.8f}", time=wire["filled_at"]),
                ordertxid=txid,
                cost=f"{last_qty * PRICE:.5f}",
            )

        _script(exec_, frames)

    venue.on_add_order = on_add_order


def _script_cancel_ack(venue: lb.KrakenLoopback, exec_: lb.WsPeer, wire: dict) -> None:

    def on_cancel_order(form: dict) -> None:
        txid = wire["txid"]
        row = venue.open_orders.pop(txid, None)
        cum = float(row["vol_exec"]) if row else 0.0
        closed = lb.closed_order(
            PAIR,
            price=f"{PRICE:.2f}",
            volume=f"{QTY:.8f}",
            status="canceled",
            vol_exec=f"{cum:.8f}",
            opentm=wire["opened_at"],
            closetm=time.time(),
        )
        venue.closed_orders[txid] = dict(closed, oflags="fciq")

        def frame() -> None:
            time.sleep(0.3)
            exec_.send_execution(lb.exec_canceled(txid, wire["cl_ord_id"], symbol=SYMBOL, qty=QTY, price=PRICE, cum_qty=cum))

        _script(exec_, frame)

    venue.on_cancel_order = on_cancel_order


def _script_spot_fills(venue: lb.KrakenLoopback, exec_: lb.WsPeer, *, pair: str, symbol: str, coin: str, fills: list) -> None:
    """Every AddOrder fills whole as a spot order, OpenPositions left as it was."""

    def on_add_order(form: dict, txid: str) -> None:
        side, volume, price = form["type"], form["volume"], form["price"]
        qty, px = float(volume), float(price)
        n = venue.txid_base + len(venue.add_orders)
        cl_ord_id = form.get("cl_ord_id")
        fills.append({"txid": txid, "side": side, "qty": qty, "price": px})
        opened_at = time.time()
        venue.open_orders[txid] = dict(lb.open_order(pair, price=price, volume=volume, side=side, opentm=opened_at), oflags="fciq")

        def frames() -> None:
            time.sleep(0.3)
            if not exec_.subscribed.wait(30):
                return
            exec_.send_execution(lb.exec_new(txid, cl_ord_id, symbol=symbol, qty=qty, price=px, side=side))
            time.sleep(0.7)
            filled_at = time.time()
            exec_.send_execution(
                lb.exec_trade(
                    txid, cl_ord_id, symbol=symbol, qty=qty, price=px, last_qty=qty, cum_qty=qty,
                    exec_id=f"TLOOP{n}-AAAAA-AAAAAA", trade_id=1000 + n, side=side,
                )
            )  # fmt: skip
            del venue.open_orders[txid]
            closed = lb.closed_order(
                pair, price=price, volume=volume, side=side, status="closed", vol_exec=volume, opentm=opened_at, closetm=filled_at
            )
            venue.closed_orders[txid] = dict(closed, oflags="fciq", price=f"{px:.5f}", cost=f"{qty * px:.5f}")
            venue.trades[f"TLOOP{n}-AAAAA-AAAAAA"] = lb.spot_trade_row(
                txid, pair, vol=volume, price=price, trade_id=1000 + n, side=side, time=filled_at
            )
            held = float(venue.balances.get(coin, lb.balance("0"))["balance"])
            held = round(held + qty if side == "buy" else held - qty, 8)
            if held > 0:
                venue.balances[coin] = lb.balance(f"{held:.8f}")
            else:
                venue.balances.pop(coin, None)

        _script(exec_, frames)

    venue.on_add_order = on_add_order


def _basket_pairs() -> dict:
    return json.loads(BASKET_FIXTURE.read_text())


@contextmanager
def _venue(pairs: dict | None = None) -> Iterator[tuple[lb.KrakenLoopback, lb.WsPeer, lb.WsPeer]]:
    """The loopback and its two peers, ClosedOrders and TradesHistory bounded by a request's `start`: every
    row this file builds is stamped at the moment its venue event happened in the run, so a start's
    reconciliation lookback reads the history it would read at Kraken."""
    with lb.serve_with_sockets(pairs or _basket_pairs()) as (venue, data, exec_):
        venue.bound_by_start = True
        yield venue, data, exec_


def _restore_lines(log: str) -> list[str]:
    return [line.split("cache restore: ", 1)[1] for line in log.splitlines() if "cache restore: " in line]


def _phase_one(valkey: _Valkey, tmp_path: Path) -> tuple[_Node, dict, dict]:
    """A node that placed one leveraged order, filled 0.4 of 1.0, and stopped with it resting: the
    store holds the order, the fill and the margin position. `wire` carries the venue's stamps --
    `opened_at`, `filled_at`, and `stopped_at`, a moment the node was down, after the fill and before
    any restart -- for a later venue to serve the same history."""
    valkey.start()
    node = _Node(tmp_path / "node", valkey.port)
    node.drop_plan("p-phase-1")
    wire: dict = {}
    with _venue() as (venue, data, exec_):
        venue.balances = {"ZEUR": lb.balance("1000.00000000")}
        _script_first_fill(venue, exec_, wire=wire)
        record = node.run(1, venue, data, exec_, window=PHASE1_WINDOW)
    wire["stopped_at"] = time.time()
    assert record["errors"] == [], record["errors"]
    assert [e["type"] for e in record["own"]][:4] == ["OrderInitialized", "OrderSubmitted", "OrderAccepted", "OrderFilled"], record[
        "own"
    ]
    [row] = node.rows()
    assert (row["state"], row["filled_qty"], row["order"]["leverage"]) == ("accepted", 0.4, 2), row
    assert row["client_order_id"] == record["own"][0]["client_order_id"]
    wire["client_order_id"] = row["client_order_id"]
    assert "trader-SHADOW-001:orders:" + row["client_order_id"] in _keys(valkey.port)
    return node, wire, record


@pytest.fixture
def phase_one(tmp_path):
    valkey = _Valkey(tmp_path / "valkey")
    try:
        node, wire, record = _phase_one(valkey, tmp_path)
        yield valkey, node, wire, record
    finally:
        valkey.stop()


def test_a_server_that_fails_its_readiness_check_is_stopped_before_the_failure_escapes(tmp_path):
    valkey = _Valkey(tmp_path / "valkey")
    valkey.acl.write_text(valkey.acl.read_text().replace(ADMIN_PASSWORD, "another-harness-password"))
    try:
        with pytest.raises(RuntimeError, match="WRONGPASS"):
            valkey.start()
        listed = subprocess.run(["pgrep", "-af", "valkey-server"], capture_output=True, text=True).stdout.splitlines()
        survivors = [line for line in listed if line.endswith(f"127.0.0.1:{valkey.port}")]
        assert (valkey.process.poll() is not None, survivors) == (True, []), survivors
    finally:
        valkey.kill()


def test_an_execution_peer_that_fails_to_start_closes_the_data_peer_before_the_failure_escapes(monkeypatch):
    closed = []

    class _Peer(lb.WsPeer):
        def __init__(self, label: str):
            if label == "exec":
                raise AssertionError("the exec WebSocket peer did not start")
            super().__init__(label)

        def close(self) -> None:
            closed.append(self.label)
            super().close()

    monkeypatch.setattr(lb, "WsPeer", _Peer)
    with pytest.raises(AssertionError, match="exec WebSocket peer"), lb.serve_with_sockets():
        pass
    assert closed == ["data"]


_BARE_CLIENT_PROBE = """
import runpy, sys
namespace = runpy.run_path(sys.argv[2], run_name="cache_restart_child_probe")
namespace["_refuse_production_defaults"]()
from cli.engine import executor
refused = []
for url in (None, "https://api.kraken.com", "http://127.0.0.2:1"):
    try:
        executor._bare_client(url)
    except AssertionError:
        refused.append(url)
executor._bare_client("http://127.0.0.1:1")
print("PROBE", repr((refused, len(namespace["RECORD"]["errors"]))))
"""


def test_the_child_refuses_a_bare_venue_client_off_the_loopback_whichever_read_asks(tmp_path):
    config = {
        "phase": 0,
        "api_key": lb.API_KEY,
        "api_secret": lb.API_SECRET,
        "password": "unused",
        "base_url": "http://127.0.0.1:1",
        "ws_public": "ws://127.0.0.1:1",
        "ws_private": "ws://127.0.0.1:1",
    }
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "PYTHONDONTWRITEBYTECODE": "1", "HOME": str(tmp_path)}
    result = subprocess.run(
        [sys.executable, "-c", _BARE_CLIENT_PROBE, json.dumps(config), str(CHILD)],
        capture_output=True,
        text=True,
        timeout=CHILD_TIMEOUT,
        cwd=REPO,
        env=env,
    )
    lines = [line for line in result.stdout.splitlines() if line.startswith("PROBE ")]
    assert lines == ["PROBE ([None, 'https://api.kraken.com', 'http://127.0.0.2:1'], 3)"], result.stdout + result.stderr


def test_a_resting_order_and_a_margin_position_are_restored_across_a_restart(phase_one):
    """No `Unresolved positions` line: the failure the operating rule stands against."""
    valkey, node, wire, _ = phase_one
    with _venue() as (venue, data, exec_):
        venue.balances = {"ZEUR": lb.balance("1000.00000000")}
        venue.open_orders[wire["txid"]] = dict(
            lb.open_order(PAIR, price=f"{PRICE:.2f}", volume=f"{QTY:.8f}", opentm=wire["opened_at"]),
            oflags="fciq",
            vol_exec="0.40000000",
            price="150.00000",
            cost="60.00000",
        )
        venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.trade_row(
            wire["txid"], PAIR, vol="0.40000000", price="150.00", trade_id=1001, time=wire["filled_at"]
        )
        venue.positions["TPOSLP-AAAAA-BBBBBB"] = dict(
            lb.margin_position(PAIR, volume="0.40000000", time=wire["filled_at"]), ordertxid=wire["txid"], cost="60.00000"
        )
        _script_cancel_ack(venue, exec_, wire)
        record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)

    assert record["errors"] == [], record["errors"]
    assert "Unresolved positions" not in record["log"]
    assert f"matched by venue_order_id {wire['txid']}" in record["log"]
    [order] = record["at_start"]["orders"]
    assert (order["client_order_id"], order["strategy_id"], order["venue_order_id"], order["filled_qty"]) == (
        wire["client_order_id"],
        "ShadowStrategy-000",
        wire["txid"],
        "0.40000000",
    )
    [position] = record["at_start"]["positions"]
    # The wheel's Position carries Decimal fields, which the child's dump writes as strings.
    assert (position["instrument_id"], position["strategy_id"], position["signed_qty"], position["avg_px_open"]) == (
        INSTRUMENT,
        "ShadowStrategy-000",
        "0.4",
        "150",
    )
    assert _restore_lines(record["log"]) == [
        "1 order(s), 1 position(s) restored",
        "position SOL/EUR.KRAKEN 0.4 @ 150 (ShadowStrategy-000)",
        f"order {wire['client_order_id']} partial, 0.40000000 of 1.00000000 filled @ 150.00",
    ]
    assert record["external"] == [], record["external"]  # every later event reaches the own topic
    # The executor: the restored set, the pass's cancel of the restored opener named with its fill
    # state, the row settled from the venue's report by the re-read pass, and the intent the sweep wrote.
    assert record["restored"] == [wire["client_order_id"]]
    assert (
        f"canceling restored order {wire['client_order_id']}, partial -- the ledger does not carry it as a resting reducer"
        in record["log"]
    )
    [row] = node.rows()
    [intent] = node.intents()
    assert (row["state"], row["filled_qty"], intent["outcome"]) == ("canceled", 0.4, "revoked")
    _reads_nothing(record)


def test_a_fill_made_while_the_engine_was_down_is_booked_from_the_trade_history(phase_one):
    valkey, node, wire, _ = phase_one
    with _venue() as (venue, data, exec_):
        venue.balances = {"ZEUR": lb.balance("1000.00000000")}
        venue.open_orders[wire["txid"]] = dict(
            lb.open_order(PAIR, price=f"{PRICE:.2f}", volume=f"{QTY:.8f}", opentm=wire["opened_at"]),
            oflags="fciq",
            vol_exec="0.70000000",
            price="150.00000",
            cost="105.00000",
        )
        venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.trade_row(
            wire["txid"], PAIR, vol="0.40000000", price="150.00", trade_id=1001, time=wire["filled_at"]
        )
        venue.trades["TLOOP2-AAAAA-AAAAAA"] = lb.trade_row(
            wire["txid"], PAIR, vol="0.30000000", price="150.00", trade_id=1002, time=wire["stopped_at"]
        )
        venue.positions["TPOSLP-AAAAA-BBBBBB"] = dict(
            lb.margin_position(PAIR, volume="0.70000000", time=wire["filled_at"]), ordertxid=wire["txid"], cost="105.00000"
        )
        _script_cancel_ack(venue, exec_, wire)
        record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)

    assert record["errors"] == [], record["errors"]
    assert "Unresolved positions" not in record["log"]
    orders = {o["strategy_id"]: o for o in record["at_start"]["orders"]}
    positions = {p["strategy_id"]: p for p in record["at_start"]["positions"]}
    assert (orders[record["strategy_id"]]["filled_qty"], orders[record["strategy_id"]]["status"]) == (
        "0.70000000",
        "PARTIALLY_FILLED",
    )
    assert {sid: (p["signed_qty"], p["avg_px_open"]) for sid, p in positions.items()} == {"ShadowStrategy-000": ("0.7", "150")}
    assert {tuple(p) for p in record["metrics"]["positions"] if p[0] == "SOL/EUR"} == {("SOL/EUR", 0.7)}
    assert _restore_lines(record["log"]) == [
        "1 order(s), 1 position(s) restored",
        "position SOL/EUR.KRAKEN 0.7 @ 150 (ShadowStrategy-000)",
        f"order {wire['client_order_id']} partial, 0.70000000 of 1.00000000 filled @ 150.00",
    ]
    # The executor: the venue's report repairs the row to the venue's figure before the pass's cancel.
    label = f"{wire['client_order_id']} (Kraken {wire['txid']})"
    assert f"adopted order {label} reconciled against the venue: 0.7 filled there against the 0.4 recorded here" in record["log"]
    [row] = node.rows()
    assert (row["filled_qty"], row["state"]) == (0.7, "canceled")
    assert [e["qty"] for e in row["events"] if e.get("event") == "reconciled"] == [pytest.approx(0.3)]


def test_an_order_cancelled_while_the_engine_was_down_is_closed_by_the_librarys_start(phase_one):
    """Mass status reads ClosedOrders before OpenPositions on this pin, so the start closes the restored
    copy from the venue's report and the startup pass finds nothing resting to cancel."""
    valkey, node, wire, _ = phase_one
    with _venue() as (venue, data, exec_):
        venue.balances = {"ZEUR": lb.balance("1000.00000000")}
        closed = lb.closed_order(
            PAIR,
            price=f"{PRICE:.2f}",
            volume=f"{QTY:.8f}",
            status="canceled",
            vol_exec="0.40000000",
            opentm=wire["opened_at"],
            closetm=wire["stopped_at"],
        )
        venue.closed_orders[wire["txid"]] = dict(closed, oflags="fciq")
        venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.trade_row(
            wire["txid"], PAIR, vol="0.40000000", price="150.00", trade_id=1001, time=wire["filled_at"]
        )
        venue.positions["TPOSLP-AAAAA-BBBBBB"] = dict(
            lb.margin_position(PAIR, volume="0.40000000", time=wire["filled_at"]), ordertxid=wire["txid"], cost="60.00000"
        )
        record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
        private_calls = list(venue.private_calls)

    assert record["errors"] == [], record["errors"]
    assert "OpenPositions" in private_calls, private_calls
    assert "ClosedOrders" in private_calls[: private_calls.index("OpenPositions")], private_calls
    [order] = record["at_start"]["orders"]
    assert (order["status"], order["is_open"], order["filled_qty"]) == ("CANCELED", False, "0.40000000")
    assert f"(matched by venue_order_id {wire['txid']}) {INSTRUMENT} [PARTIALLY_FILLED] -> [CANCELED]" in record["log"]
    assert _restore_lines(record["log"]) == [
        "0 order(s), 1 position(s) restored",
        f"position {INSTRUMENT} 0.4 @ 150 (ShadowStrategy-000)",
    ]
    # The executor: the row written from its own venue read, no stale copy left, no cancel sent.
    assert "ClosedOrders" in private_calls[private_calls.index("OpenPositions") :], private_calls
    assert "CancelOrder" not in private_calls, private_calls
    assert "its stale open copy stays in the Cache" not in record["log"]
    [row] = node.rows()
    [intent] = node.intents()
    assert (row["state"], row["filled_qty"], intent["outcome"]) == ("canceled", 0.4, "revoked")


@pytest.mark.parametrize("with_order_qty", [True, False], ids=["with-order_qty", "without-order_qty"])
def test_a_trade_frame_on_a_restored_open_order_is_booked_twice_by_the_library(phase_one, with_order_qty):
    """The row is the previous process's reducer, which the startup pass keeps, so the order is still
    open when the `trade` frame (last 0.2, cumulative 0.6) lands. The name holds for the frame with
    `order_qty`; without it, the shape of Kraken's live `trade` frames (T0226's resolution), the library
    rewrites the copy `FILLED` instead, and the case follows that copy to the next start's cancel by txid."""
    valkey, node, wire, _ = phase_one
    node.mark_row_reducer(wire["client_order_id"])
    with _venue() as (venue, data, exec_):
        venue.balances = {"ZEUR": lb.balance("1000.00000000")}
        venue.open_orders[wire["txid"]] = dict(
            lb.open_order(PAIR, price=f"{PRICE:.2f}", volume=f"{QTY:.8f}", opentm=wire["opened_at"]),
            oflags="fciq",
            vol_exec="0.40000000",
            price="150.00000",
            cost="60.00000",
        )
        venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.trade_row(
            wire["txid"], PAIR, vol="0.40000000", price="150.00", trade_id=1001, time=wire["filled_at"]
        )
        venue.positions["TPOSLP-AAAAA-BBBBBB"] = dict(
            lb.margin_position(PAIR, volume="0.40000000", time=wire["filled_at"]), ordertxid=wire["txid"], cost="60.00000"
        )

        def later() -> None:
            if not exec_.subscribed.wait(60):
                return
            time.sleep(8)  # past the startup pass, which keeps the reducer resting
            exec_.send_execution(
                lb.exec_trade(
                    wire["txid"], wire["cl_ord_id"], symbol=SYMBOL, qty=QTY, price=PRICE, last_qty=0.2, cum_qty=0.6,
                    exec_id="TLOOP3-AAAAA-AAAAAA", trade_id=1003, with_order_qty=with_order_qty,
                )
            )  # fmt: skip
            venue.open_orders[wire["txid"]].update(vol_exec="0.60000000", cost="90.00000")
            venue.trades["TLOOP3-AAAAA-AAAAAA"] = lb.trade_row(
                wire["txid"], PAIR, vol="0.20000000", price="150.00", trade_id=1003, time=time.time()
            )
            venue.positions["TPOSLP-AAAAA-BBBBBB"].update(vol="0.60000000", cost="90.00000")

        _script(exec_, later)
        record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
        cancels = list(venue.cancel_forms)
        holdings = venue.holdings()

    assert record["errors"] == [], record["errors"]
    assert cancels == [], cancels  # the pass kept the reducer
    assert "Generated inferred fill" in record["log"]
    [order] = record["at_end"]["orders"]
    if with_order_qty:
        fills = [e for e in record["own"] if e["type"] == "OrderFilled"]
        assert [(e["last_qty"], e["reconciliation"]) for e in fills] == [("0.20000000", True), ("0.20000000", True)], fills
        assert (order["status"], order["filled_qty"]) == ("PARTIALLY_FILLED", "0.80000000")  # the venue's cumulative figure is 0.6
    else:
        assert [(e["type"], e["reconciliation"], e.get("last_qty")) for e in record["own"]] == [
            ("OrderUpdated", True, None),
            ("OrderFilled", True, "0.20000000"),
        ], record["own"]
        assert (order["status"], order["quantity"], order["filled_qty"]) == ("FILLED", "0.60000000", "0.60000000")
        assert (
            f"Rejecting fill that would cause overfill for {wire['client_order_id']}: order.quantity=0.60000000, "
            "order.filled_qty=0.60000000, fill.last_qty=0.20000000, would result in filled_qty=0.80000000"
        ) in record["log"]
    # The executor: new fills credit the row nothing, the re-read pass repairs it to the venue's 0.6,
    # and the kept reducer's intent stays pending on its open row.
    assert record["restored"] == [wire["client_order_id"]]
    [row] = node.rows()
    fills = [e for e in row["events"] if e.get("event") == "fill"]
    assert [(e["qty"], e.get("credited")) for e in fills] == [(0.4, None), (0.2, 0.0)] + [(0.2, 0.0)] * with_order_qty
    assert "the re-read pass reads 1 restored row(s) with a fill since its last read against the venue" in record["log"]
    assert (row["filled_qty"], row["state"]) == (pytest.approx(0.6), "accepted")
    [intent] = node.intents()
    assert intent["outcome"] == "pending"
    # The realized baseline over a real restored position: each fill's publish reads this process's own
    # realizations, the previous run's left in the baseline.
    assert record["metrics"]["realized"] and set(record["metrics"]["realized"]) == {0.0}, record["metrics"]["realized"]
    if with_order_qty:
        return

    # The next start: the copy comes back FILLED, which the library's reconciliation cannot move back to the
    # venue's open order, and the pass cancels the remainder at Kraken by its txid.
    with _venue() as (venue, data, exec_):
        venue.hold(holdings)
        _script_cancel_ack(venue, exec_, wire)
        record = node.run(3, venue, data, exec_, window=PHASE2_WINDOW)
        cancels = list(venue.cancel_forms)
        resting = dict(venue.open_orders)
        closed = dict(venue.closed_orders)

    assert record["errors"] == [], record["errors"]
    [order] = record["at_start"]["orders"]
    assert (order["status"], order["filled_qty"]) == ("FILLED", "0.60000000")
    assert f"Cannot project reconciliation fill for {wire['client_order_id']}: Invalid order state transition" in record["log"]
    assert [form.get("txid") for form in cancels] == [wire["txid"]]
    assert (resting, closed[wire["txid"]]["status"], closed[wire["txid"]]["vol_exec"]) == ({}, "canceled", "0.60000000")
    assert (
        f"cancelled {wire['client_order_id']} (Kraken {wire['txid']}) at Kraken by its txid -- Kraken listed it open (ACCEPTED, "
        "0.6 of 1 filled) while the Cache reads it FILLED, which no cancel through the Cache reaches; its row reads canceled"
    ) in record["log"]
    [row] = node.rows()
    assert (row["state"], row["filled_qty"], row["events"][-1].get("event")) == ("canceled", pytest.approx(0.6), "recancelled")
    # The intent is the re-read pass's, which the cancel armed and which waits past this window for the gate's first
    # idle refresh, where nothing rests.
    [intent] = node.intents()
    assert intent["outcome"] == "pending"


@pytest.mark.parametrize("with_order_qty", [True, False], ids=["with-order_qty", "without-order_qty"])
def test_a_trade_frame_on_a_restored_opener_racing_the_passs_cancel_is_booked_twice_and_the_row_settles_at_the_venues_figure(
    phase_one, with_order_qty
):
    """The D7 race: the restored opener the startup pass cancels takes a `trade` frame (last 0.2,
    cumulative 0.6) between the pass's cancel and the venue's ack. The library books it twice, 0.8 on
    a copy the ack then closes, and flags the ack `reconciliation` -- its fill-decrease handling, so
    the row reads `ambiguous` until the re-read pass reads the venue's closed report; both fills
    credit the row nothing, the pass repairs it to the venue's 0.6 and closes it `canceled`, and the
    intent the sweep wrote at the cancel stays `revoked`."""
    valkey, node, wire, _ = phase_one
    with _venue() as (venue, data, exec_):
        venue.balances = {"ZEUR": lb.balance("1000.00000000")}
        venue.open_orders[wire["txid"]] = dict(
            lb.open_order(PAIR, price=f"{PRICE:.2f}", volume=f"{QTY:.8f}", opentm=wire["opened_at"]),
            oflags="fciq",
            vol_exec="0.40000000",
            price="150.00000",
            cost="60.00000",
        )
        venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.trade_row(
            wire["txid"], PAIR, vol="0.40000000", price="150.00", trade_id=1001, time=wire["filled_at"]
        )
        venue.positions["TPOSLP-AAAAA-BBBBBB"] = dict(
            lb.margin_position(PAIR, volume="0.40000000", time=wire["filled_at"]), ordertxid=wire["txid"], cost="60.00000"
        )
        _script_cancel_ack(venue, exec_, wire)
        ack = venue.on_cancel_order

        def trade_then_ack(form: dict) -> None:
            # Inside the venue's CancelOrder: the frame and the listings it moves land before the answer.
            exec_.send_execution(
                lb.exec_trade(
                    wire["txid"], wire["cl_ord_id"], symbol=SYMBOL, qty=QTY, price=PRICE, last_qty=0.2, cum_qty=0.6,
                    exec_id="TLOOP3-AAAAA-AAAAAA", trade_id=1003, with_order_qty=with_order_qty,
                )
            )  # fmt: skip
            venue.open_orders[wire["txid"]].update(vol_exec="0.60000000", cost="90.00000")
            venue.trades["TLOOP3-AAAAA-AAAAAA"] = lb.trade_row(
                wire["txid"], PAIR, vol="0.20000000", price="150.00", trade_id=1003, time=time.time()
            )
            venue.positions["TPOSLP-AAAAA-BBBBBB"].update(vol="0.60000000", cost="90.00000")
            ack(form)

        venue.on_cancel_order = trade_then_ack
        record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
        cancels = list(venue.cancel_forms)

    assert record["errors"] == [], record["errors"]
    assert [form.get("txid") for form in cancels] == [wire["txid"]]
    assert "Generated inferred fill" in record["log"]
    assert [(e["type"], e["reconciliation"]) for e in record["own"]] == [
        ("OrderPendingCancel", False),
        ("OrderFilled", True),
        ("OrderFilled", True),
        ("OrderCanceled", True),
    ], record["own"]
    [order] = record["at_end"]["orders"]
    assert (order["status"], order["filled_qty"]) == ("CANCELED", "0.80000000")  # the venue's cumulative figure is 0.6
    [row] = node.rows()
    fills = [e for e in row["events"] if e.get("event") == "fill"]
    assert [(e["qty"], e.get("credited")) for e in fills] == [(0.4, None), (0.2, 0.0), (0.2, 0.0)], fills
    assert "its row reads ambiguous until the re-read pass settles it" in record["log"]
    assert "the re-read pass reads 1 restored row(s) with a fill since its last read against the venue" in record["log"]
    assert (
        f"a fill on restored order {row['client_order_id']} credits nothing until the venue is read -- the next restart is taken flat"
        in record["log"]
    )
    assert (row["state"], row["filled_qty"]) == ("canceled", pytest.approx(0.6))
    assert [e["qty"] for e in row["events"] if e.get("event") == "reconciled"] == [pytest.approx(0.2)]
    [intent] = node.intents()
    assert intent["outcome"] == "revoked"


def _seed_restored_opener(venue: lb.KrakenLoopback, wire: dict) -> None:
    """What the venue holds for `_phase_one`'s order at the restart: open, 0.4 of 1.0 filled, its trade and its margin position."""
    venue.balances = {"ZEUR": lb.balance("1000.00000000")}
    venue.open_orders[wire["txid"]] = dict(
        lb.open_order(PAIR, price=f"{PRICE:.2f}", volume=f"{QTY:.8f}", opentm=wire["opened_at"]),
        oflags="fciq",
        vol_exec="0.40000000",
        price="150.00000",
        cost="60.00000",
    )
    venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.trade_row(
        wire["txid"], PAIR, vol="0.40000000", price="150.00", trade_id=1001, time=wire["filled_at"]
    )
    venue.positions["TPOSLP-AAAAA-BBBBBB"] = dict(
        lb.margin_position(PAIR, volume="0.40000000", time=wire["filled_at"]), ordertxid=wire["txid"], cost="60.00000"
    )


def _part_fill(
    venue: lb.KrakenLoopback, exec_: lb.WsPeer, wire: dict, *, last: float, cum: float, n: int, with_order_qty: bool
) -> None:
    """One part-fill of `_phase_one`'s order: the venue's listings move, then the stream's `trade` frame says so."""
    trade_id = f"TLOOP{n}-AAAAA-AAAAAA"
    venue.open_orders[wire["txid"]].update(vol_exec=f"{cum:.8f}", cost=f"{cum * PRICE:.5f}")
    venue.trades[trade_id] = lb.trade_row(
        wire["txid"], PAIR, vol=f"{last:.8f}", price="150.00", trade_id=1000 + n, time=time.time()
    )
    venue.positions["TPOSLP-AAAAA-BBBBBB"].update(vol=f"{cum:.8f}", cost=f"{cum * PRICE:.5f}")
    exec_.send_execution(
        lb.exec_trade(
            wire["txid"], wire["cl_ord_id"], symbol=SYMBOL, qty=QTY, price=PRICE, last_qty=last, cum_qty=cum,
            exec_id=trade_id, trade_id=1000 + n, with_order_qty=with_order_qty,
        )
    )  # fmt: skip


def _before_the_pass(exec_: lb.WsPeer, then) -> None:
    """`then` a second after the execution socket subscribes."""

    def later() -> None:
        if exec_.subscribed.wait(60):
            time.sleep(1)
            then()

    _script(exec_, later)


@pytest.mark.parametrize("with_order_qty", [False, True], ids=["without-order_qty", "with-order_qty"])
def test_a_part_fill_landing_before_the_startup_pass_leaves_no_remainder_resting_at_kraken(phase_one, with_order_qty):
    """The restored opener, 0.4 of 1.0 filled, takes a `trade` frame (last 0.2, cumulative 0.6) before the
    startup pass. Without `order_qty` the library rewrites its copy to 0.6, FILLED, which no cancel through
    the Cache reaches, and the pass cancels the order at Kraken by its txid; with it, the copy is booked
    twice and stays open, and the pass cancels it through the Cache. Either way Kraken's order ends."""
    valkey, node, wire, _ = phase_one
    with _venue() as (venue, data, exec_):
        _seed_restored_opener(venue, wire)
        _script_cancel_ack(venue, exec_, wire)
        _before_the_pass(exec_, lambda: _part_fill(venue, exec_, wire, last=0.2, cum=0.6, n=3, with_order_qty=with_order_qty))
        record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
        cancels = list(venue.cancel_forms)
        resting = dict(venue.open_orders)
        closed = dict(venue.closed_orders)

    assert record["errors"] == [], record["errors"]
    assert [form.get("txid") for form in cancels] == [wire["txid"]]
    assert (resting, closed[wire["txid"]]["status"], closed[wire["txid"]]["vol_exec"]) == ({}, "canceled", "0.60000000")
    [row] = node.rows()
    cid = row["client_order_id"]
    assert (row["state"], row["filled_qty"]) == ("canceled", pytest.approx(0.6))
    [order] = record["at_end"]["orders"]
    if with_order_qty:
        assert [(e["type"], e["reconciliation"]) for e in record["own"]] == [
            ("OrderFilled", True),
            ("OrderFilled", True),
            ("OrderPendingCancel", False),
            ("OrderCanceled", True),
        ], record["own"]
        assert (order["status"], order["quantity"], order["filled_qty"]) == ("CANCELED", "1.00000000", "0.80000000")
        assert f"canceling restored order {cid}, partial -- the ledger does not carry it as a resting reducer" in record["log"]
        assert "at Kraken by its txid" not in record["log"]
    else:
        assert (order["status"], order["quantity"], order["filled_qty"]) == ("FILLED", "0.60000000", "0.60000000")
        assert (
            f"cancelled {cid} (Kraken {wire['txid']}) at Kraken by its txid -- Kraken listed it open (ACCEPTED, 0.6 of 1 "
            "filled) while the Cache reads it FILLED, which no cancel through the Cache reaches; its row reads canceled"
        ) in record["log"]
        assert f"canceling restored order {cid}" not in record["log"]
        assert [e.get("event") for e in row["events"]][-1] == "recancelled"


def test_a_part_fill_racing_the_startup_passs_cancel_by_txid_is_dropped_by_the_library_and_the_re_read_pass_books_it(
    phase_one,
):
    """The rewrite's second part-fill (last 0.3, cumulative 0.9) lands inside the pass's cancel by txid. The
    library rejects it against the closed copy, so no event reaches the row, which reads 0.6 at the cancel;
    the re-read pass, armed by the rewrite's inferred fill on the event path (and again by the cancel) and
    run once the gate's first idle refresh has read the engine armed, reads Kraken's closed record, repairs
    the row to 0.9 and writes the intent."""
    valkey, node, wire, _ = phase_one
    with _venue() as (venue, data, exec_):
        _seed_restored_opener(venue, wire)
        _script_cancel_ack(venue, exec_, wire)
        ack = venue.on_cancel_order

        def fill_then_ack(form: dict) -> None:
            _part_fill(venue, exec_, wire, last=0.3, cum=0.9, n=4, with_order_qty=False)
            ack(form)

        venue.on_cancel_order = fill_then_ack
        _before_the_pass(exec_, lambda: _part_fill(venue, exec_, wire, last=0.2, cum=0.6, n=3, with_order_qty=False))
        record = node.run(2, venue, data, exec_, window=REREAD_WINDOW)
        closed = dict(venue.closed_orders)

    assert record["errors"] == [], record["errors"]
    assert (closed[wire["txid"]]["status"], closed[wire["txid"]]["vol_exec"]) == ("canceled", "0.90000000")
    assert "fill.last_qty=0.30000000, would result in filled_qty=0.90000000" in record["log"]
    [order] = record["at_end"]["orders"]
    assert (order["status"], order["filled_qty"]) == ("FILLED", "0.60000000")
    [row] = node.rows()
    assert (row["state"], row["filled_qty"]) == ("canceled", pytest.approx(0.9))
    assert [e.get("event") for e in row["events"] if e.get("event") in ("reconciled", "recancelled")] == [
        "reconciled", "recancelled", "reconciled",
    ]  # fmt: skip
    [intent] = node.intents()
    assert (intent["outcome"], intent["filled_qty"], intent["reasons"]) == (
        "revoked", pytest.approx(0.9), ["the restored opener ended partly filled"],
    )  # fmt: skip


def _cold_start(tmp_path: Path, *, fill_minutes_ago: int | None = None) -> tuple[_Node, dict, dict, list, list]:
    """A node that placed a spot buy, filled 0.4 of 1.0, and stopped with it resting; the store lost, a fresh
    server on the same port; and a start over a venue still listing the order open at 0.4, its fill in the
    trade history -- stamped `fill_minutes_ago` before the start and the order a minute before that, where
    given. The order is a spot one, so the venue has no margin position for the start to fail on. Returns
    the node, the venue's stamps, the start's record, the cancels it sent and its private reads."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        node.drop_plan("p-spot", leverage=None)
        wire: dict = {}
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_first_fill(venue, exec_, wire=wire)
            record = node.run(1, venue, data, exec_, window=PHASE1_WINDOW)
        assert record["errors"] == [], record["errors"]
        [row] = node.rows()
        assert (row["state"], row["filled_qty"], row["order"]["leverage"]) == ("accepted", 0.4, None)
        wire["client_order_id"] = row["client_order_id"]
        assert len(_keys(valkey.port)) > 0
        valkey.kill()
        valkey.start()
        assert _keys(valkey.port) == []
        if fill_minutes_ago is not None:
            wire["filled_at"] = time.time() - fill_minutes_ago * 60
            wire["opened_at"] = wire["filled_at"] - 60
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000"), "SOL": lb.balance("0.40000000")}
            venue.open_orders[wire["txid"]] = dict(
                lb.open_order(PAIR, price=f"{PRICE:.2f}", volume=f"{QTY:.8f}", opentm=wire["opened_at"]),
                oflags="fciq",
                vol_exec="0.40000000",
                price="150.00000",
                cost="60.00000",
            )
            venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.trade_row(
                wire["txid"], PAIR, vol="0.40000000", price="150.00", trade_id=1001, time=wire["filled_at"]
            )
            _script_cancel_ack(venue, exec_, wire)
            record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
            cancels = list(venue.cancel_forms)
            calls = list(venue.private_calls)
    finally:
        valkey.stop()
    return node, wire, record, cancels, calls


def _history_read_by_the_pass(calls: list[str]) -> list[str]:
    """The trade-history reads between the start's mass status, which ends at its OpenPositions read, and the
    pass's first cancel: the withdrawal check's own read (`_trades_cover`) is the only one there."""
    return [name for name in calls[calls.index("OpenPositions") + 1 : calls.index("CancelOrder")] if name == "TradesHistory"]


def _external_copy(record: dict) -> tuple:
    [external] = record["at_start"]["orders"]
    return tuple(external[key] for key in ("client_order_id", "strategy_id", "venue_order_id", "status", "filled_qty", "is_open"))


def test_an_empty_cache_beside_open_ledger_rows_is_a_cold_start_the_pass_reconciles_as_today(tmp_path):
    """An empty namespace is a cold start, never a refusal. The order filled 0.4 before the stop: the
    library creates the EXTERNAL copy from the venue's report with that fill applied, PARTIALLY_FILLED and
    no position, and the pass reads the venue's report for it at the ledger's 0.4, so no trip and no
    trade-history read -- on this pin D19's cover is held by `tests/test_engine_executor_withdrawal.py`'s
    `test_a_cold_starts_order_figure_short_of_the_ledger_is_no_withdrawal_when_the_trade_history_covers_it`."""
    node, wire, record, cancels, calls = _cold_start(tmp_path)

    assert record["errors"] == [], record["errors"]
    assert _restore_lines(record["log"]) == ["0 order(s), 0 position(s) restored"]
    assert record["restored"] == [wire["txid"]]  # the EXTERNAL copy reconciliation created, in the set under its txid
    assert f"Created external order {wire['txid']}" in record["log"]
    assert _external_copy(record) == (wire["txid"], "EXTERNAL", wire["txid"], "PARTIALLY_FILLED", "0.40000000", True)
    assert record["at_start"]["positions"] == []
    assert "execution kill switch tripped" not in record["log"]
    assert "reads 0 filled on its order figure" not in record["log"]
    assert _history_read_by_the_pass(calls) == [], calls
    assert f"canceling adopted resting order {wire['txid']} -- the ledger does not carry it as a resting reducer" in record["log"]
    assert [form.get("txid") for form in cancels] == [wire["txid"]]
    assert [e["client_order_id"] for e in record["external"]][:1] == [wire["txid"]]
    # The row settles at the venue's 0.4, canceled by the pass.
    [row] = node.rows()
    fills = [e for e in row["events"] if e.get("event") == "fill"]
    assert [(e["qty"], e.get("credited")) for e in fills] == [(0.4, None)], fills
    assert (row["filled_qty"], row["state"]) == (0.4, "canceled")
    [intent] = node.intents()
    assert intent["outcome"] == "revoked"


def test_a_cold_start_whose_lookback_misses_the_fill_trips_nothing_on_the_librarys_copy_at_zero(tmp_path):
    """The fill landed 721 minutes before the start, past the reconciliation lookback's 720, as on an opener
    that part-filled more than twelve hours before a restart that found the store empty. The library creates
    the EXTERNAL copy at ACCEPTED with nothing filled, below the ledger's 0.4: the copy spec 00120 D19 was
    ruled on, there with the fill read and not applied. The pass reads the restored copy at the venue (D6),
    whose report reads the ledger's 0.4, so the check never reads the copy's 0: no kill trip and no
    trade-history read, which a check on the copy's figure would make."""
    node, wire, record, cancels, calls = _cold_start(tmp_path, fill_minutes_ago=721)

    assert record["errors"] == [], record["errors"]
    assert _restore_lines(record["log"]) == ["0 order(s), 0 position(s) restored"]
    assert "Received 1 order(s), 0 fill(s), 0 position(s)" in record["log"]
    assert f"Created external order {wire['txid']} ({wire['txid']}) for {INSTRUMENT} [ACCEPTED]" in record["log"]
    assert _external_copy(record) == (wire["txid"], "EXTERNAL", wire["txid"], "ACCEPTED", "0.00000000", True)
    assert record["restored"] == [wire["txid"]]
    assert "execution kill switch tripped" not in record["log"]
    assert "reads 0 filled on its order figure" not in record["log"]
    assert _history_read_by_the_pass(calls) == [], calls
    assert f"canceling adopted resting order {wire['txid']} -- the ledger does not carry it as a resting reducer" in record["log"]
    assert [form.get("txid") for form in cancels] == [wire["txid"]]
    assert f"Generated inferred fill for {wire['txid']}: qty=0.40000000" in record["log"]
    assert [(e["type"], e.get("last_qty"), e["reconciliation"]) for e in record["external"]] == [
        ("OrderPendingCancel", None, False),
        ("OrderFilled", "0.40000000", True),
        ("OrderCanceled", None, True),
    ], record["external"]
    [row] = node.rows()
    fills = [e for e in row["events"] if e.get("event") == "fill"]
    assert [(e["qty"], e.get("credited")) for e in fills] == [(0.4, None), (0.4, 0.0)], fills
    assert (row["filled_qty"], row["state"]) == (0.4, "canceled")
    [intent] = node.intents()
    assert intent["outcome"] == "revoked"


def _open_positions(dump: dict) -> list[tuple[str, float]]:
    return sorted((p["strategy_id"], p["signed_qty"]) for p in dump["positions"] if p["is_open"])


_SOL = {"pair": PAIR, "symbol": SYMBOL, "coin": "SOL", "quote": SOL_QUOTE}
# Kraken's own spellings: the pair `XDGEUR`, the BalanceEx code `XXDG`, which the adapter reports as `DOGE`.
_DOGE = {"pair": "XDGEUR", "symbol": "DOGE/EUR", "coin": "XXDG", "quote": ("DOGE/EUR.KRAKEN", "0.2", "0.3")}
_EUR_ONLY = {"balances": {"ZEUR": lb.balance("1000.00000000")}}


def _spot_process(node: _Node, n: int, holdings: dict, leg: dict = _SOL, *, pairs: dict | None = None) -> tuple[dict, dict, list]:
    """One node process over a venue holding `holdings`: its record, the venue's holdings afterwards,
    and the fills."""
    fills: list = []
    with _venue(pairs) as (venue, data, exec_):
        venue.hold(holdings)
        _script_spot_fills(venue, exec_, pair=leg["pair"], symbol=leg["symbol"], coin=leg["coin"], fills=fills)
        record = node.run(n, venue, data, exec_, window=PHASE1_WINDOW, quote=leg["quote"])
        record["private_calls"] = list(venue.private_calls)
        return record, venue.holdings(), fills


_BUMP = "the nautilus build the tree pins no longer does what this test recorded of it"


def _reads_nothing(record: dict) -> None:
    counts = record["metrics"]["reconciliation_positions"]
    assert counts and not any(counts), (
        f"{_BUMP}: a position the library's reconciliation did not book no longer reads 0 on the count the page reads, "
        f"or no read of it ran: {counts}"
    )


def test_a_start_holds_the_venues_floor_over_the_stored_instrument(tmp_path):
    basket = _basket_pairs()
    eth = next(key for key, row in basket.items() if row.get("altname") == "ETHEUR")

    def listing(floor: str) -> dict:
        return basket | {eth: basket[eth] | {"ordermin": floor}}

    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        first, _, _ = _spot_process(node, 1, _EUR_ONLY, pairs=listing("0.002"))
        stored = _keys(valkey.port)
        second, _, _ = _spot_process(node, 2, _EUR_ONLY, pairs=listing("0.001"))
    finally:
        valkey.stop()

    assert first["errors"] == [] and second["errors"] == []
    assert "trader-SHADOW-001:instruments:ETH/EUR.KRAKEN" in stored
    floors = [record["venue_state_at_start"]["ordermin"]["ETH/EUR"] for record in (first, second)]
    assert floors == [0.002, 0.001], f"{_BUMP}: a start no longer takes the venue's floor over the stored instrument: {floors}"


def test_a_restored_spot_lot_comes_back_at_the_lot_with_no_external_short_and_the_account_keeps_its_coin(tmp_path):
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        node.drop_plan("p-spot-buy", leverage=None)
        bought, holdings, _ = _spot_process(node, 1, _EUR_ONLY)
        node.drop_spot_sell("p-spot-sell", qty=QTY)
        held, sold_out, _ = _spot_process(node, 2, holdings)
        flat, _, _ = _spot_process(node, 3, sold_out)
    finally:
        valkey.stop()

    for record in (bought, held, flat):
        assert record["errors"] == [], record["errors"]
        assert "Unresolved positions" not in record["log"]
    assert [(row["order"]["side"], row["state"], row["filled_qty"]) for row in node.rows()] == [
        ("buy", "filled", QTY),
        ("sell", "filled", QTY),
    ], node.rows()
    assert (holdings["balances"]["SOL"]["balance"], "SOL" in sold_out["balances"]) == (f"{QTY:.8f}", False)

    assert "OpenPositions" in held["private_calls"] and holdings["positions"] == {}, held["private_calls"]
    assert (_restore_lines(held["log"]), _open_positions(held["at_start"])) == (
        ["0 order(s), 1 position(s) restored", f"position {INSTRUMENT} 1 @ 150 (ShadowStrategy-000)"],
        [("ShadowStrategy-000", "1")],
    ), (
        f"{_BUMP}: a restart over a spot lot under spot_account_type=MARGIN no longer restores the lot alone, under the "
        "strategy and at the lot; an EXTERNAL line beside it is upstream #5181's offset back. Rung 3's held figure "
        "(docs/research/00.master-plan.md §12) rests on this restore -- re-read it against what a restart restores now: "
        f"{_restore_lines(held['log'])}"
    )
    buy = node.rows()[0]["client_order_id"]
    orders = [order["client_order_id"] for order in held["at_start"]["orders"]]
    assert buy in orders, (
        f"{_BUMP}: the buy behind a spot lot held across a restart no longer comes back with its order in the store, "
        f"so the 0 below would not read its tags: {buy}, {orders}"
    )
    _reads_nothing(held)
    assert held["venue_state_at_start"]["positions"][SYMBOL] == QTY, (
        f"{_BUMP}: the venue record's position for a spot lot held across a restart is no longer the lot"
    )
    assert "the venue holds" not in held["log"], (
        f"{_BUMP}: the startup pass now reads Kraken's balance and the Cache apart over a restored spot lot"
    )
    gauge = [qty for symbol, qty in held["metrics"]["positions"] if symbol == SYMBOL]
    assert (gauge[0], gauge[-1]) == (QTY, 0.0), gauge

    assert _open_positions(held["at_end"]) == [], (
        f"{_BUMP}: the engine's sale of a restored spot lot no longer leaves the Cache with nothing open: "
        f"{_open_positions(held['at_end'])}"
    )
    settled = [qty for symbol, qty in flat["metrics"]["positions"] if symbol == SYMBOL]
    assert (_restore_lines(flat["log"]), _open_positions(flat["at_start"]), settled, "the venue holds" in flat["log"]) == (
        ["0 order(s), 0 position(s) restored"],
        [],
        [0.0],
        False,
    ), (
        f"{_BUMP}: a restart after a restored spot lot was sold whole no longer leaves the Cache with nothing open: "
        f"{_restore_lines(flat['log'])}"
    )

    stale = (
        "`draft-plan`'s cap on a sell reads the venue record's balances as a figure taken at a start, raised by a later "
        "start and never lowered -- re-read it, and the clearing of the stored account before an entry, against what the "
        "account carries now"
    )
    assert "SOL" not in bought["venue_state_at_end"]["balances"], (
        f"{_BUMP}: the account the venue record is built from now carries a coin inside the process that bought it. "
        f"{stale}: {bought['venue_state_at_end']['balances']}"
    )
    assert held["venue_state_at_start"]["balances"].get("SOL") == QTY, (
        f"{_BUMP}: a restart with the lot held no longer puts the coin on the account at the venue's balance. "
        f"{stale}: {held['venue_state_at_start']['balances']}"
    )
    assert (held["venue_state_at_end"]["balances"].get("SOL"), flat["venue_state_at_start"]["balances"].get("SOL")) == (QTY, QTY), (
        f"{_BUMP}: the account no longer keeps a coin at the lot once it is sold whole and the node restarted with the "
        f"venue's balance at 0. {stale}: {held['venue_state_at_end']['balances']} at the selling process's end, "
        f"{flat['venue_state_at_start']['balances']} after the restart"
    )


def _lines(log: str, text: str) -> list[str]:
    return [line for line in log.splitlines() if text in line]


def test_a_doge_lot_held_across_two_restarts_loads_the_account_at_each_start_and_the_account_carries_it_as_doge(tmp_path):
    # A pair whose base no process registers, beside the basket: no start may log an ERROR over it.
    basket = _basket_pairs()
    pairs = basket | {"QQQZEUR": basket["ADAEUR"] | {"base": "QQQZ", "altname": "QQQZEUR", "wsname": "QQQZ/EUR"}}
    valkey = _Valkey(tmp_path / "valkey")
    stored: list[list[str]] = []
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        node.drop_plan("p-doge-buy", leverage=None, notional_eur=25.0, symbol=_DOGE["symbol"])
        bought, holdings, [fill] = _spot_process(node, 1, _EUR_ONLY, _DOGE, pairs=pairs)
        stored.append(_keys(valkey.port))
        first, _, _ = _spot_process(node, 2, holdings, _DOGE, pairs=pairs)
        stored.append(_keys(valkey.port))
        second, _, _ = _spot_process(node, 3, holdings, _DOGE, pairs=pairs)
    finally:
        valkey.stop()

    lot = fill["qty"]
    for record in (bought, first, second):
        assert record["errors"] == [], record["errors"]
        assert "at_start" in record and "Unresolved positions" not in record["log"]
    assert holdings["balances"]["XXDG"]["balance"] == f"{lot:.8f}"

    failed_loads = [_lines(record["log"], "Failed to load account") for record in (bought, first, second)]
    assert failed_loads == [[], [], []], (
        f"{_BUMP}: a restart with DOGE held fails the stored account's load again, as 2.0.0rc6.dev20260921 did on the "
        f"code `XDG` -- read what the venue record then carries for the coin: {failed_loads}"
    )
    balances = [record["venue_state_at_start"]["balances"] for record in (first, second)]
    assert [b.get("DOGE") for b in balances] == [lot, lot] and not any("XDG" in b for b in balances), (
        f"{_BUMP}: the account no longer carries the coin as `DOGE`, and only as `DOGE`, at the lot after each restart "
        f"-- the venue record's balance for DOGE is read from it: {balances}"
    )

    held = ["trader-SHADOW-001:currencies:QQQZ", "trader-SHADOW-001:instruments:QQQZ/EUR.KRAKEN"]
    qqqz = [[key for key in keys if "QQQZ" in key] for keys in stored]
    assert qqqz == [held, held], (
        f"{_BUMP}: the store no longer holds the unregistered pair's currency and instrument before the two starts that "
        f"load them, so the burst below no longer reads a load that met them: {qqqz}"
    )

    # Any line naming the pair, not one build's wording: the load-failure wording moves between builds.
    burst = [_lines(record["log"], "QQQZ") for record in (bought, first, second)]
    assert burst == [[], [], []], (
        f"{_BUMP}: a pair whose base currency no process registers is now named by a start's log, as "
        f"2.0.0rc6.dev20260921's start-up ERROR burst named such pairs: {burst}"
    )


def _silent_listener() -> tuple[int, threading.Event]:
    """A TCP listener on 127.0.0.1 that accepts and never writes: a proxy up with no backend."""
    server = socket.socket()
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(("127.0.0.1", 0))
    server.listen(64)
    stop = threading.Event()
    held: list = []

    def accept() -> None:
        server.settimeout(0.5)
        while not stop.is_set():
            try:
                held.append(server.accept()[0])
            except socket.timeout:
                continue
        for conn in held:
            conn.close()
        server.close()

    threading.Thread(target=accept, daemon=True).start()
    return server.getsockname()[1], stop


_UNREACHABLE_ERRORS = {
    "refused": "run raised RuntimeError: failed to create cache database backing: Connection refused (os error 111): "
    "Connection refused (os error 111)",
    "silent": "run raised RuntimeError: failed to create cache database backing: timed out: timed out",
}


_UNSCANNED = {"refused": "ConnectionRefusedError", "silent": "TimeoutError"}


def _scan_budget(monkeypatch) -> float:
    """The longest the start's orphan scan waits on a cache that never answers, ahead of the node's own budget: each
    attempt's connect and first reply under the backing's two timeouts, and the waits between attempts."""
    monkeypatch.setenv(_CACHE_PASSWORD_VAR, ENGINE_PASSWORD)
    db = _redis_cache_config(EngineConfig(cache=CacheSettings(enabled=True, username=ENGINE_USER)))
    waits = sum(min(db.factor * db.exponent_base**n / 1000, db.max_delay) for n in range(db.number_of_retries))
    return (db.number_of_retries + 1) * (db.connection_timeout + db.response_timeout) + waits


@pytest.mark.parametrize("shape", ["refused", "silent"])
def test_the_cache_unreachable_at_start_fails_inside_the_budget_without_touching_the_venue(tmp_path, monkeypatch, shape):
    """No server runs in either shape, so no server version moves the budget these bounds hold."""
    # The child's timeout carries the scan's budget, spent before the node's own.
    timeout = CHILD_TIMEOUT + _scan_budget(monkeypatch)
    port, stop = (1, None) if shape == "refused" else _silent_listener()
    node = _Node(tmp_path / "node", port)
    try:
        with lb.serve_with_sockets(_basket_pairs()) as (venue, data, exec_):
            record = node.run(1, venue, data, exec_, window=PHASE1_WINDOW, valkey_port=port, timeout=timeout)
            private_calls = list(venue.private_calls)
    finally:
        if stop is not None:
            stop.set()
    assert record["errors"] == [_UNREACHABLE_ERRORS[shape]], record["errors"]
    assert "at_start" not in record  # no strategy started
    # The scan's own budget runs out first, and the start goes on to the node's.
    unscanned = f"orphan currency scan: the cache was not read in 11 attempt(s), the last {_UNSCANNED[shape]}"
    assert (record["registered"], len(_lines(record["log"], unscanned))) == ([], 1), record["log"][-3000:]
    assert private_calls == [], private_calls
    bound = 20 if shape == "refused" else 90
    assert record["run_secs"] < bound, (shape, record["run_secs"])
    if shape == "silent":
        assert record["run_secs"] > 40, record["run_secs"]


def test_the_cache_killed_mid_run_leaves_the_engine_trading_and_the_store_behind(tmp_path):
    valkey = _Valkey(tmp_path / "valkey")
    node = _Node(tmp_path / "node", valkey.port)
    node.drop_plan("p-first")
    wire: dict = {}
    orders: list[str] = []
    # Set by the `finally` before it stops the server: the scripting thread starts no server after it.
    done = threading.Event()
    threads: list[threading.Thread] = []
    try:
        valkey.start()
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}

            def on_add_order(form: dict, txid: str) -> None:
                orders.append(txid)
                n = len(orders)
                wire[txid] = form.get("cl_ord_id")
                opened_at = time.time()
                venue.open_orders[txid] = dict(
                    lb.open_order(PAIR, price=f"{PRICE:.2f}", volume=f"{QTY:.8f}", opentm=opened_at), oflags="fciq"
                )

                def frames() -> None:
                    time.sleep(0.3)
                    if not exec_.subscribed.wait(30):
                        return
                    exec_.send_execution(lb.exec_new(txid, wire[txid], symbol=SYMBOL, qty=QTY, price=PRICE))
                    time.sleep(0.7)
                    filled_at = time.time()
                    exec_.send_execution(
                        lb.exec_trade(
                            txid, wire[txid], symbol=SYMBOL, qty=QTY, price=PRICE, last_qty=QTY, cum_qty=QTY,
                            exec_id=f"TLOOP{n}-AAAAA-AAAAAA", trade_id=1000 + n,
                        )
                    )  # fmt: skip
                    venue.open_orders.pop(txid, None)
                    closed = lb.closed_order(
                        PAIR,
                        price=f"{PRICE:.2f}",
                        volume=f"{QTY:.8f}",
                        status="closed",
                        vol_exec=f"{QTY:.8f}",
                        opentm=opened_at,
                        closetm=filled_at,
                    )
                    venue.closed_orders[txid] = dict(closed, oflags="fciq")
                    if n == 1:
                        time.sleep(2)
                        valkey.kill()
                        node.drop_plan("p-second")
                        if done.wait(12):
                            return
                        valkey.start()

                threads.append(_script(exec_, frames))

            venue.on_add_order = on_add_order
            record = node.run(1, venue, data, exec_, window=32)
        keys_at_return = _keys(valkey.port)
    finally:
        done.set()
        for thread in threads:
            thread.join(30)
        valkey.stop()

    assert record["errors"] == [], record["errors"]
    assert len(orders) == 2, orders
    fills = [(e["client_order_id"], e["last_qty"]) for e in record["own"] if e["type"] == "OrderFilled"]
    assert len(fills) == 2 and fills[0][0] != fills[1][0], fills
    rows = {row["client_order_id"]: row for row in node.rows()}
    assert {row["state"] for row in rows.values()} == {"filled"}, rows
    intents = [i["outcome"] for i in node.intents()]
    assert intents == ["filled", "filled"], intents
    log = record["log"]
    assert re.search(r"\[ERROR\] SHADOW-001\.nautilus_infrastructure::redis::cache: (broken pipe|Connection refused)", log), log[
        -3000:
    ]
    assert re.search(
        r"\[WARN\] SHADOW-001\.nautilus_infrastructure::redis::cache: Cannot update order in Redis, no existing state at", log
    ), log[-3000:]
    second = fills[1][0]
    assert f"trader-SHADOW-001:orders:{second}" not in keys_at_return, keys_at_return


# What reconciliation imported is in `at_start`, taken when the strategy starts, so no executor tick is waited for.
IMPORT_WINDOW = 1
HISTORY_TXID, HISTORY_TRADE = "OHIST1-AAAAA-BBBBBB", "THIST1-AAAAA-AAAAAA"


def _start_over_one_history_fill(node: _Node, phase: int, *, minutes_before: int) -> dict:
    """One start over a venue whose history is one spot buy of 0.5, closed filled `minutes_before` the
    child is launched, so at least that long before the start's own clock."""
    with _venue() as (venue, data, exec_):
        venue.balances = {"ZEUR": lb.balance("1000.00000000")}
        at = time.time() - minutes_before * 60
        closed = lb.closed_order(
            PAIR, price=f"{PRICE:.2f}", volume="0.50000000", status="closed", vol_exec="0.50000000", opentm=at, closetm=at
        )
        venue.closed_orders[HISTORY_TXID] = dict(closed, oflags="fciq", price=f"{PRICE:.5f}", cost=f"{0.5 * PRICE:.5f}")
        venue.trades[HISTORY_TRADE] = lb.spot_trade_row(
            HISTORY_TXID, PAIR, vol="0.50000000", price=f"{PRICE:.2f}", trade_id=2001, time=at
        )
        return node.run(phase, venue, data, exec_, window=IMPORT_WINDOW)


def test_a_start_imports_a_history_fill_from_719_minutes_before_it_and_nothing_of_the_same_fill_from_721(tmp_path):
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        outside = _start_over_one_history_fill(node, 1, minutes_before=721)
        valkey.kill()
        valkey.start()
        inside = _start_over_one_history_fill(node, 2, minutes_before=719)
    finally:
        valkey.stop()

    for record in (outside, inside):
        assert record["errors"] == [], record["errors"]
        assert _restore_lines(record["log"]) == ["0 order(s), 0 position(s) restored"]
    assert (outside["at_start"]["orders"], outside["at_start"]["positions"]) == ([], [])
    [order] = inside["at_start"]["orders"]
    assert (order["venue_order_id"], order["strategy_id"], order["status"], order["filled_qty"], order["trade_ids"]) == (
        HISTORY_TXID,
        "EXTERNAL",
        "FILLED",
        "0.50000000",
        [HISTORY_TRADE],
    )


def test_a_start_reads_the_account_the_engines_own_client_configs_name(tmp_path):
    """The child replaces only the venue endpoints of node.py's two client configs, so a start asks the venue for the
    engine's own account: the margin account's balance in the asset `margin_balance_asset` names and its open
    positions, `spot_account_type`'s MARGIN branch, beside the private socket's token and the mass status's reads."""
    asked: list[tuple[str, dict]] = []
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            answer = venue.answer

            def recorded(method, path, query, form):
                asked.append((path, form))
                return answer(method, path, query, form)

            venue.answer = recorded
            record = node.run(1, venue, data, exec_, window=IMPORT_WINDOW)
    finally:
        valkey.stop()

    assert record["errors"] == [], record["errors"]
    assert "at_start" in record
    # The nonce signs each read, and `start` is the reconciliation lookback, the 719/721-minute case's.
    reads = sorted(
        (path.removeprefix("/0/private/"), sorted((k, v) for k, v in form.items() if k not in ("nonce", "start")))
        for path, form in asked
        if path.startswith("/0/private/")
    )
    assert reads == [
        ("BalanceEx", []),
        ("ClosedOrders", [("ofs", "0"), ("trades", "true")]),
        ("GetWebSocketsToken", []),
        ("OpenOrders", [("trades", "true")]),
        ("OpenPositions", []),
        ("TradeBalance", [("asset", "ZEUR")]),
        ("TradesHistory", [("ofs", "0"), ("trades", "true")]),
    ], f"a start no longer asks the venue for the account node.py's client configs name, or {_BUMP}: {reads}"


HAND_TXID, HAND_TRADE = "OHAND1-AAAAA-BBBBBB", "THAND1-AAAAA-AAAAAA"


def _script_hand_buy(venue: lb.KrakenLoopback, exec_: lb.WsPeer) -> None:
    """A buy of 0.5 no plan placed, filling whole while the node runs: neither frame carries a client order id."""

    def later() -> None:
        if not exec_.subscribed.wait(60):
            return
        time.sleep(8)  # past the startup pass
        opened_at = time.time()
        exec_.send_execution(lb.exec_new(HAND_TXID, None, symbol=SYMBOL, qty=0.5, price=PRICE))
        time.sleep(0.5)
        exec_.send_execution(
            lb.exec_trade(
                HAND_TXID, None, symbol=SYMBOL, qty=0.5, price=PRICE, last_qty=0.5, cum_qty=0.5, exec_id=HAND_TRADE, trade_id=7001,
            )
        )  # fmt: skip
        filled_at = time.time()
        closed = lb.closed_order(
            PAIR,
            price=f"{PRICE:.2f}",
            volume="0.50000000",
            status="closed",
            vol_exec="0.50000000",
            opentm=opened_at,
            closetm=filled_at,
        )
        venue.closed_orders[HAND_TXID] = dict(closed, oflags="fciq", price=f"{PRICE:.5f}", cost=f"{0.5 * PRICE:.5f}")
        venue.trades[HAND_TRADE] = lb.spot_trade_row(
            HAND_TXID, PAIR, vol="0.50000000", price=f"{PRICE:.2f}", trade_id=7001, time=filled_at
        )
        venue.balances["SOL"] = lb.balance("0.50000000")

    _script(exec_, later)


def test_a_position_the_library_booked_is_counted_and_a_hand_orders_is_not(tmp_path):
    # No order or trade behind the row: with its fill in the history a start imports that order as `VENUE` and mints nothing.
    row = dict(lb.margin_position(PAIR, volume="0.50000000", time=time.time()), ordertxid=HAND_TXID, cost="75.00000")
    starts = []
    valkey = _Valkey(tmp_path / "leveraged" / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "leveraged" / "node", valkey.port)
        for phase in (1, 2):
            with _venue() as (venue, data, exec_):
                venue.balances = {"ZEUR": lb.balance("1000.00000000")}
                venue.positions["THANDP-AAAAA-BBBBBB"] = row
                starts.append(node.run(phase, venue, data, exec_, window=PHASE2_WINDOW))
    finally:
        valkey.stop()

    tagged = []
    for record in starts:
        assert record["errors"] == [], record["errors"]
        held = [p for p in record["at_start"]["positions"] if p["is_open"]]
        assert [(p["id"], p["strategy_id"], p["signed_qty"]) for p in held] == [(f"{INSTRUMENT}-EXTERNAL", "EXTERNAL", "0.5")], (
            f"{_BUMP}: a leveraged row the Cache does not hold no longer comes back from a start as one position under `EXTERNAL`: {held}"
        )
        tagged.append([cid for cid, tags in held[0]["order_tags"].items() if "RECONCILIATION" in (tags or [])])
        counts = record["metrics"]["reconciliation_positions"]
        assert counts == [1], (
            f"{_BUMP}: the count the page reads no longer reads that position once, at the cold start and again out of the "
            f"store at the next, where a lost tag would quiet the page at the one start it exists for: {counts}, {held}"
        )
        warnings = [line.split(" - ", 1)[1] for line in _lines(record["log"], "reconciliation minted") if " WARNING " in line]
        assert warnings == [
            f"position {INSTRUMENT}-EXTERNAL under EXTERNAL, 0.5, holds an order nautilus's reconciliation minted, {tagged[-1]} "
            "-- see infra/runbooks/engine.md#zcrypto-engine-reconciliation-position"
        ], f"{_BUMP}: the WARNING no longer names that position's id, strategy, quantity and tagged order: {warnings}"
    assert len(tagged[0]) == 1 and tagged[0] == tagged[1], (
        f"{_BUMP}: the one order the first start minted no longer carries `RECONCILIATION`, or the next start no longer "
        f"reads it back from the store: {tagged}"
    )

    valkey = _Valkey(tmp_path / "hand" / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "hand" / "node", valkey.port)
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_hand_buy(venue, exec_)
            live = node.run(1, venue, data, exec_, window=PHASE2_WINDOW)
            holdings = venue.holdings()
        with _venue() as (venue, data, exec_):
            venue.hold(holdings)
            restart = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
    finally:
        valkey.stop()

    assert live["errors"] == [] and restart["errors"] == [], (live["errors"], restart["errors"])
    held = [
        (p["id"], p["strategy_id"], p["signed_qty"], list(p["order_tags"]))
        for p in restart["at_start"]["positions"]
        if p["is_open"]
    ]
    assert (_open_positions(live["at_end"]), held) == (
        [("EXTERNAL", "0.5")],
        [(f"{INSTRUMENT}-EXTERNAL", "EXTERNAL", "0.5", [HAND_TXID])],
    ), (
        f"{_BUMP}: a hand order's fill seen live no longer comes back from a restart as a position under `EXTERNAL` "
        f"holding that order: {_open_positions(live['at_end'])}, {held}"
    )
    orders = [order["client_order_id"] for order in restart["at_start"]["orders"]]
    assert HAND_TXID in orders, (
        f"{_BUMP}: a hand order's fill seen live no longer comes back from a restart with the order in the store, "
        f"so the 0 below would not read its tags: {orders}"
    )
    _reads_nothing(restart)


CLOSE_TRADE = "TCLOSE-AAAAA-AAAAAA"


def _script_resting_reducer(venue: lb.KrakenLoopback, exec_: lb.WsPeer, reducer: dict) -> None:
    """The margin close the plan places: acknowledged, and resting unfilled when the node stops."""

    def on_add_order(form: dict, txid: str) -> None:
        reducer.update(txid=txid, price=form["price"], volume=form["volume"], opened_at=time.time())
        venue.open_orders[txid] = dict(
            lb.open_order(PAIR, price=form["price"], volume=form["volume"], side="sell", opentm=reducer["opened_at"]), oflags="fciq"
        )

        def frame() -> None:
            time.sleep(0.3)
            if exec_.subscribed.wait(30):
                exec_.send_execution(
                    lb.exec_new(txid, form.get("cl_ord_id"), symbol=SYMBOL, qty=QTY, price=float(form["price"]), side="sell")
                )

        _script(exec_, frame)

    venue.on_add_order = on_add_order


def test_a_close_the_first_start_missed_across_two_starts(tmp_path):
    # The engine's own reducer: a hand close's older fill goes to its order alone on 2.0.0rc9.dev20261101 too, so it separates no build.
    wire: dict = {}
    reducer: dict = {}
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        node.drop_plan("p-open")
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_first_fill(venue, exec_, last_qty=QTY, wire=wire)
            node.run(1, venue, data, exec_, window=PHASE1_WINDOW)

        def held(venue: lb.KrakenLoopback, *, vol_closed: str) -> None:
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            venue.txid_base = 1
            opener = lb.closed_order(
                PAIR,
                price=f"{PRICE:.2f}",
                volume=f"{QTY:.8f}",
                status="closed",
                vol_exec=f"{QTY:.8f}",
                opentm=wire["opened_at"],
                closetm=wire["filled_at"],
            )
            venue.closed_orders[wire["txid"]] = dict(opener, oflags="fciq", price=f"{PRICE:.5f}", cost=f"{QTY * PRICE:.5f}")
            venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.trade_row(
                wire["txid"], PAIR, vol=f"{QTY:.8f}", price="150.00", trade_id=1001, time=wire["filled_at"]
            )
            # A part-close in Kraken's row shape: a pair left with no row is compared with nothing, and mints nothing.
            venue.positions["TPOSLP-AAAAA-BBBBBB"] = dict(
                lb.margin_position(PAIR, volume=f"{QTY:.8f}", time=wire["filled_at"]),
                vol_closed=vol_closed,
                ordertxid=wire["txid"],
                cost=f"{QTY * PRICE:.5f}",
            )

        node._drop(
            "p-close",
            {"symbol": SYMBOL, "side": "sell", "action": "close", "mode": "execute", "notional_eur": PRICE * QTY, "leverage": 2},
        )
        with _venue() as (venue, data, exec_):
            held(venue, vol_closed="0.00000000")
            _script_resting_reducer(venue, exec_, reducer)
            node.run(2, venue, data, exec_, window=PHASE1_WINDOW)
        closed_at = time.time()

        def filled_while_down(venue: lb.KrakenLoopback) -> None:
            held(venue, vol_closed="0.40000000")
            venue.open_orders[reducer["txid"]] = dict(
                lb.open_order(PAIR, price=reducer["price"], volume=reducer["volume"], side="sell", opentm=reducer["opened_at"]),
                oflags="fciq",
                vol_exec="0.40000000",
                price=f"{float(reducer['price']):.5f}",
                cost=f"{0.4 * float(reducer['price']):.5f}",
            )

        with _venue() as (venue, data, exec_):
            filled_while_down(venue)
            first = node.run(3, venue, data, exec_, window=PHASE1_WINDOW)
        with _venue() as (venue, data, exec_):
            filled_while_down(venue)
            venue.trades[CLOSE_TRADE] = dict(
                lb.trade_row(
                    reducer["txid"], PAIR, vol="0.40000000", price=reducer["price"], trade_id=1009, side="sell", time=closed_at
                ),
                posstatus="closed",
            )
            second = node.run(4, venue, data, exec_, window=PHASE1_WINDOW)
    finally:
        valkey.stop()

    assert first["errors"] == [] and second["errors"] == [], (first["errors"], second["errors"])
    completes = [
        [line.split("KRAKEN: ", 1)[1] for line in _lines(record["log"], "Reconciliation complete")] for record in (first, second)
    ]
    assert completes == [
        ["reconciled=1, external=0, external_open=0, fills=0, positions=1, in_sync=0, filtered=0"],
        ["reconciled=1, external=0, external_open=0, fills=1, positions=0, in_sync=0, filtered=0"],
    ], (
        f"{_BUMP}: the first start no longer books the close it missed as one position difference, or the second no longer "
        f"takes the closing fill with no second difference; upstream's dd8afce410 may have moved, which 2.0.0rc9.dev20261101 "
        f"read `positions=1` at the second start for: {completes}"
    )

    [minted] = [p for p in first["at_start"]["positions"] if p["strategy_id"] == "EXTERNAL"]
    assert (minted["signed_qty"], list(minted["order_tags"].values()), closed_at * 1e9 < minted["ts_opened"]) == (
        "-0.4",
        [["RECONCILIATION"]],
        True,
    ), (
        f"{_BUMP}: the first start no longer books the gap as one `RECONCILIATION` order under `EXTERNAL`, opened after the "
        f"close it missed, so the second start no longer holds a fill older than that position: {minted}, {closed_at}"
    )

    counts = [record["metrics"]["reconciliation_positions"] for record in (first, second)]
    assert counts == [[1], [1]], (
        f"{_BUMP}: the count the page reads no longer stands at 1 at both starts of this route, where 2.0.0rc9.dev20261101 "
        f"read 0 at the second, the offset closed: {counts}"
    )

    [closing] = [order for order in second["at_end"]["orders"] if order["venue_order_id"] == reducer["txid"]]
    assert (closing["strategy_id"], closing["status"], closing["filled_qty"], closing["trade_ids"], closing["tags"]) == (
        "ShadowStrategy-000",
        "PARTIALLY_FILLED",
        "0.40000000",
        [CLOSE_TRADE],
        None,
    ), f"{_BUMP}: the closing fill no longer lands on the engine's own reducer: {closing}"
    reached = [p["id"] for p in second["at_end"]["positions"] if CLOSE_TRADE in p["trade_ids"]]
    assert reached == [], (
        f"{_BUMP}: the closing fill older than the minted position now reaches a position, where it went to the order alone: {reached}"
    )

    assert _open_positions(second["at_end"]) == [("EXTERNAL", "-0.4"), ("ShadowStrategy-000", "1")], (
        f"{_BUMP}: the engine's own position no longer stands at the 1 Kraken no longer holds, beside the minted offset, "
        f"after the second start: {_open_positions(second['at_end'])}"
    )
    netted = [record["venue_state_at_start"]["positions"][SYMBOL] for record in (first, second)]
    assert netted == [0.6, 0.6], (
        f"{_BUMP}: the venue record no longer nets the own position and the offset to Kraken's 0.6, the figure sizing reads: {netted}"
    )

    said = {
        "venue_holds": [line for line in _lines(second["log"], "the venue holds") if SYMBOL in line],
        "order_state_only": _lines(second["log"], "to order state only"),
        "the_trade_above_info": [line for line in _lines(second["log"], CLOSE_TRADE) if "[INFO]" not in line],
    }
    assert said == {"venue_holds": [], "order_state_only": [], "the_trade_above_info": []}, (
        f"{_BUMP}: a line now says the closing fill went to the order alone, where the second start said nothing above INFO "
        f"-- read it, and whether the page's runbook can now name this route: {said}"
    )


# --- orders the venue never answers, at the engine's stated recovery policy ------------------------

# Past the library's whole in-flight ladder on a cancel sent at the first tick, and the pass after it.
UNANSWERED_WINDOW = 60
_TIMED_OUT = {"type": "OrderCancelRejected", "reconciliation": True, "reason": "INFLIGHT_TIMEOUT"}


def _script_unanswered(venue: lb.KrakenLoopback, exec_: lb.WsPeer, wire: dict, *, new: bool, cancel: str) -> None:
    """AddOrder rests the order at the venue under its `cl_ord_id`, `new` sending its acknowledgement frame.
    `cancel` is what the venue does with a cancel: `silent` executes it and sends no frame, `answered` executes
    it and sends the `canceled` frame, and `lost-once` drops the first and treats the next as `answered`."""

    def on_add_order(form: dict, txid: str) -> None:
        wire.update(txid=txid, cl_ord_id=form.get("cl_ord_id"), price=form["price"], volume=form["volume"], opened_at=time.time())
        venue.open_orders[txid] = dict(
            lb.open_order(PAIR, price=form["price"], volume=form["volume"], cl_ord_id=wire["cl_ord_id"], opentm=wire["opened_at"]),
            oflags="fciq",
        )

        def frame() -> None:
            time.sleep(0.3)
            if exec_.subscribed.wait(30):
                exec_.send_execution(
                    lb.exec_new(txid, wire["cl_ord_id"], symbol=SYMBOL, qty=float(form["volume"]), price=float(form["price"]))
                )

        if new:
            _script(exec_, frame)

    venue.on_add_order = on_add_order
    _script_unanswered_cancel(venue, exec_, wire, cancel)


def _script_unanswered_cancel(venue: lb.KrakenLoopback, exec_: lb.WsPeer, wire: dict, cancel: str) -> None:
    seen: list[dict] = []

    def on_cancel_order(form: dict) -> None:
        seen.append(form)
        if cancel == "lost-once" and len(seen) == 1:
            return
        row = venue.open_orders.pop(wire["txid"], None)
        if row is None:
            return
        venue.closed_orders[wire["txid"]] = dict(
            lb.closed_order(
                PAIR,
                price=wire["price"],
                volume=wire["volume"],
                status="canceled",
                cl_ord_id=wire["cl_ord_id"],
                opentm=wire["opened_at"],
                closetm=time.time(),
            ),
            oflags="fciq",
        )

        def frame() -> None:
            time.sleep(0.3)
            exec_.send_execution(
                lb.exec_canceled(
                    wire["txid"],
                    wire["cl_ord_id"],
                    symbol=SYMBOL,
                    qty=float(wire["volume"]),
                    price=float(wire["price"]),
                    cum_qty=0.0,
                )
            )

        if cancel != "silent":
            _script(exec_, frame)

    venue.on_cancel_order = on_cancel_order


def _one_plan(node: _Node, plan_id: str, mode: str) -> None:
    node._drop(plan_id, {"symbol": SYMBOL, "side": "buy", "action": "open", "mode": mode, "notional_eur": PRICE * QTY})


def _own(record: dict, *keys: str) -> list:
    """The strategy's own order events as their type, or as a dict of `keys` where given."""
    return [{key: event[key] for key in ("type", *keys) if key in event} if keys else event["type"] for event in record["own"]]


def _executor_lines(log: str, level: str) -> list[str]:
    return [line.split(" - ", 1)[1] for line in log.splitlines() if f" {level} zcrypto.engine.executor " in line]


def _cancel_kraken_executed_in_silence(tmp_path: Path, valkey: _Valkey) -> tuple[_Node, dict, dict]:
    """A node whose `rest-cancel` order Kraken accepted and whose cancel Kraken executed without a frame: the
    library times the cancel out and re-opens its copy, the pass reads the order closed at Kraken, and the
    node stops with the row settled and the copy still open in the store."""
    valkey.start()
    node = _Node(tmp_path / "node", valkey.port)
    _one_plan(node, "p-silent", "rest-cancel")
    wire: dict = {}
    with _venue() as (venue, data, exec_):
        venue.balances = {"ZEUR": lb.balance("1000.00000000")}
        _script_unanswered(venue, exec_, wire, new=True, cancel="silent")
        record = node.run(1, venue, data, exec_, window=UNANSWERED_WINDOW)
        wire["closed"] = dict(venue.closed_orders)
        assert venue.open_orders == {} and len(venue.cancel_forms) == 1, venue.cancel_forms
    assert record["errors"] == [], record["errors"]
    assert _own(record, "reconciliation", "reason")[-2:] == [{"type": "OrderPendingCancel", "reconciliation": False}, _TIMED_OUT], (
        record["own"]
    )
    [row] = node.rows()
    [copy] = record["at_end"]["orders"]
    assert (row["state"], copy["status"], copy["is_open"]) == ("canceled", "ACCEPTED", True), (row, copy)
    wire["client_order_id"] = row["client_order_id"]
    [stale] = _lines(record["log"], "its stale open copy stays in the Cache and no cancel is sent")
    assert f"order {row['client_order_id']} is canceled at the venue" in stale, stale
    return node, wire, record


def test_a_cancel_kraken_never_got_times_out_strands_the_intent_and_is_re_cancelled_by_the_pass(tmp_path):
    """The plan's own order rests and its cancel is lost. The `cancelling` deadline strands the intent and arms the pass,
    the library's ladder re-opens the copy, on its flagged rejection or a flagged acceptance, and the pass, finding
    the order still open at Kraken, cancels it by its Kraken id: Kraken's frame closes the copy and the row."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        _one_plan(node, "p-lost", "rest-cancel")
        wire: dict = {}
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_unanswered(venue, exec_, wire, new=True, cancel="lost-once")
            record = node.run(1, venue, data, exec_, window=UNANSWERED_WINDOW)
            cancels = list(venue.cancel_forms)
            assert venue.open_orders == {} and list(venue.closed_orders) == [wire["txid"]]
    finally:
        valkey.stop()
    assert record["errors"] == [], record["errors"]
    # A flagged OrderAccepted is the library's re-read of the order while the cancel is out, and how many arrive is not
    # this case's to count: they are left out here, and the two cancels below pin that none of them drew a cancel. A
    # run that draws one has the order read ACCEPTED and out of flight from there, so the timeout's flagged rejection
    # belongs to the runs that drew none.
    flagged_acceptance = {"type": "OrderAccepted", "reconciliation": True}
    own = _own(record, "reconciliation")
    undone = [] if flagged_acceptance in own else [{"type": "OrderCancelRejected", "reconciliation": True}]
    assert [event for event in own if event != flagged_acceptance][2:] == [
        {"type": "OrderAccepted", "reconciliation": False},
        {"type": "OrderPendingCancel", "reconciliation": False},
        *undone,
        {"type": "OrderCanceled", "reconciliation": False},
    ], record["own"]
    assert [form.get("txid") for form in cancels] == [wire["txid"], wire["txid"]], cancels  # the lost one, then the pass's
    [row] = node.rows()
    [intent] = node.intents()
    assert (row["state"], intent["outcome"]) == ("canceled", "ambiguous"), (row, intent)
    [line] = _lines(record["log"], "re-cancelled")
    assert (
        f"re-cancelled {row['client_order_id']} (Kraken {wire['txid']}) -- it rested at Kraken (ACCEPTED) after a cancel " in line
    )
    assert "this engine could not get answered; its row reads canceled" in line, line
    [copy] = record["at_end"]["orders"]
    assert (copy["status"], copy["is_open"]) == ("CANCELED", False), copy
    assert not _lines(record["log"], "was REJECTED by the venue"), record["log"][-3000:]


# Past the acknowledgement wait, the `cancelling` deadline after it, and the pass after that.
LATE_ACCEPTANCE_WINDOW = 95


def _script_evidence_behind_a_lost_cancel(venue: lb.KrakenLoopback, exec_: lb.WsPeer, wire: dict, *, evidence: str) -> None:
    """AddOrder rests the order at the venue under its `cl_ord_id`. The first cancel is lost: its REST call is
    answered, the order stays open and no frame follows. A second later the venue shows it holds the order:
    `trade`, a 0.4 fill of an order whose `new` frame went out at the submission, or `new`, that acknowledgement
    held back until then. A later cancel is executed and answered with the `canceled` frame at the order's fill."""
    seen: list[dict] = []

    def acknowledge() -> None:
        exec_.send_execution(
            lb.exec_new(wire["txid"], wire["cl_ord_id"], symbol=SYMBOL, qty=float(wire["volume"]), price=float(wire["price"]))
        )

    def on_add_order(form: dict, txid: str) -> None:
        wire.update(txid=txid, cl_ord_id=form.get("cl_ord_id"), price=form["price"], volume=form["volume"], opened_at=time.time())
        venue.open_orders[txid] = dict(
            lb.open_order(PAIR, price=form["price"], volume=form["volume"], cl_ord_id=wire["cl_ord_id"], opentm=wire["opened_at"]),
            oflags="fciq",
        )

        def frame() -> None:
            time.sleep(0.3)
            if exec_.subscribed.wait(30):
                acknowledge()

        if evidence == "trade":
            _script(exec_, frame)

    def fill() -> None:
        txid, price = wire["txid"], float(wire["price"])
        wire["filled_at"] = time.time()
        venue.open_orders[txid].update(vol_exec="0.40000000", price=f"{price:.5f}", cost=f"{0.4 * price:.5f}")
        venue.trades["TLOOP1-AAAAA-AAAAAA"] = lb.spot_trade_row(
            txid, PAIR, vol="0.40000000", price=wire["price"], trade_id=1001, time=wire["filled_at"]
        )
        venue.balances = {"ZEUR": lb.balance(f"{1000.0 - 0.4 * price:.8f}"), "SOL": lb.balance("0.40000000")}
        exec_.send_execution(
            lb.exec_trade(
                txid, wire["cl_ord_id"], symbol=SYMBOL, qty=float(wire["volume"]), price=price, last_qty=0.4, cum_qty=0.4,
                exec_id="TLOOP1-AAAAA-AAAAAA", trade_id=1001,
            )
        )  # fmt: skip

    def on_cancel_order(form: dict) -> None:
        seen.append(form)
        if len(seen) == 1:

            def later() -> None:
                time.sleep(1.0)
                (fill if evidence == "trade" else acknowledge)()

            _script(exec_, later)
            return
        row = venue.open_orders.pop(wire["txid"], None)
        if row is None:
            return
        venue.closed_orders[wire["txid"]] = dict(
            lb.closed_order(
                PAIR,
                price=wire["price"],
                volume=wire["volume"],
                status="canceled",
                vol_exec=row["vol_exec"],
                cl_ord_id=wire["cl_ord_id"],
                opentm=wire["opened_at"],
                closetm=time.time(),
            ),
            oflags="fciq",
        )

        def frame() -> None:
            time.sleep(0.3)
            exec_.send_execution(
                lb.exec_canceled(
                    wire["txid"],
                    wire["cl_ord_id"],
                    symbol=SYMBOL,
                    qty=float(wire["volume"]),
                    price=float(wire["price"]),
                    cum_qty=float(row["vol_exec"]),
                )
            )

        _script(exec_, frame)

    venue.on_add_order = on_add_order
    venue.on_cancel_order = on_cancel_order


def _evidence_behind_a_lost_cancel(tmp_path: Path, plan_id: str, mode: str, *, evidence: str, window: int) -> tuple:
    """One node whose plan's order meets `_script_evidence_behind_a_lost_cancel`. Returns the node, the venue's
    stamps, the run's record, the cancels the venue got and its open and closed orders at the stop."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        _one_plan(node, plan_id, mode)
        wire: dict = {}
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_evidence_behind_a_lost_cancel(venue, exec_, wire, evidence=evidence)
            record = node.run(1, venue, data, exec_, window=window)
            cancels = list(venue.cancel_forms)
            held = (dict(venue.open_orders), dict(venue.closed_orders))
    finally:
        valkey.stop()
    print("own events:", _own(record, "reconciliation", "last_qty", "reason"))
    return node, wire, record, cancels, held


def _re_cancelled_line(record: dict, row: dict, wire: dict) -> None:
    """The pass's one line for `row`; Kraken's `open` reads ACCEPTED in the adapter's report whatever has filled."""
    [line] = _lines(record["log"], "re-cancelled")
    said = f"re-cancelled {row['client_order_id']} (Kraken {wire['txid']}) -- it rested at Kraken (ACCEPTED) after a cancel "
    assert said in line and "this engine could not get answered; its row reads canceled" in line, line


def test_a_fill_behind_a_cancel_kraken_never_got_leaves_the_remainder_to_the_pass_which_re_cancels_it(tmp_path):
    """The plan's own order rests, its cancel is lost, and a second later 0.4 of it fills. The library keeps the copy
    PENDING_CANCEL through the fill and its ladder then refuses the cancel, flagged, leaving the copy part filled
    and open; the pass reads the order open at Kraken and cancels the remainder by its Kraken id."""
    node, wire, record, cancels, (open_, closed) = _evidence_behind_a_lost_cancel(
        tmp_path, "p-fill-behind", "rest-cancel", evidence="trade", window=UNANSWERED_WINDOW
    )

    assert record["errors"] == [], record["errors"]
    assert _own(record, "reconciliation", "last_qty", "reason")[2:] == [
        {"type": "OrderAccepted", "reconciliation": False},
        {"type": "OrderPendingCancel", "reconciliation": False},
        {"type": "OrderFilled", "reconciliation": False, "last_qty": "0.40000000"},
        _TIMED_OUT,
        {"type": "OrderCanceled", "reconciliation": False, "reason": "User requested"},
    ], record["own"]
    assert [form.get("txid") for form in cancels] == [wire["txid"], wire["txid"]], cancels  # the lost one, then the pass's
    assert open_ == {} and [(txid, row["vol_exec"]) for txid, row in closed.items()] == [(wire["txid"], "0.40000000")], (
        open_,
        closed,
    )
    [row] = node.rows()
    [intent] = node.intents()
    assert (row["state"], row["filled_qty"], intent["outcome"], intent["filled_qty"]) == ("canceled", 0.4, "ambiguous", 0.4), (
        row,
        intent,
    )
    _re_cancelled_line(record, row, wire)
    [copy] = record["at_end"]["orders"]
    assert (copy["status"], copy["is_open"], copy["filled_qty"]) == ("CANCELED", False, "0.40000000"), copy
    assert not _lines(record["log"], "was REJECTED by the venue"), record["log"][-3000:]


def test_a_late_acknowledgement_behind_a_lost_cancel_of_an_unacknowledged_submission_is_re_cancelled_by_the_pass(tmp_path):
    """Kraken takes the order and acknowledges nothing, the executor cancels it by its client order id, and that cancel
    is lost. The acknowledgement then arrives: the copy reads ACCEPTED and out of flight, so the library times nothing
    out and publishes no more. The `cancelling` deadline strands the intent and arms the pass, which reads the order
    open at Kraken and cancels it by the Kraken id the acknowledgement gave."""
    node, wire, record, cancels, (open_, closed) = _evidence_behind_a_lost_cancel(
        tmp_path, "p-late-ack", "execute", evidence="new", window=LATE_ACCEPTANCE_WINDOW
    )

    assert record["errors"] == [], record["errors"]
    assert _own(record, "reconciliation", "reason") == [
        {"type": "OrderInitialized", "reconciliation": False},
        {"type": "OrderSubmitted", "reconciliation": None},
        {"type": "OrderPendingCancel", "reconciliation": False},
        {"type": "OrderAccepted", "reconciliation": False},
        {"type": "OrderCanceled", "reconciliation": False, "reason": "User requested"},
    ], record["own"]
    # The revoke by client order id, lost, then the pass's by the Kraken id.
    assert [(form.get("cl_ord_id"), form.get("txid")) for form in cancels] == [(wire["cl_ord_id"], None), (None, wire["txid"])], (
        cancels
    )
    assert open_ == {} and list(closed) == [wire["txid"]], (open_, closed)
    [row] = node.rows()
    [intent] = node.intents()
    assert (row["state"], intent["outcome"]) == ("canceled", "ambiguous"), (row, intent)
    assert intent["reasons"] == ["no venue answer within 30s of the cancelling"], intent
    _re_cancelled_line(record, row, wire)
    [copy] = record["at_end"]["orders"]
    assert (copy["status"], copy["is_open"]) == ("CANCELED", False), copy
    assert not _lines(record["log"], "was REJECTED by the venue"), record["log"][-3000:]


def test_a_cancel_kraken_executed_in_silence_settles_the_row_and_the_next_start_closes_the_stale_copy(tmp_path):
    """The store a stop leaves behind an unacknowledged cancel holds the order open; a start inside the
    reconciliation lookback reads Kraken's closed row and closes the copy, and the executor sends nothing."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        node, wire, _first = _cancel_kraken_executed_in_silence(tmp_path, valkey)
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            venue.closed_orders.update(wire["closed"])
            record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
            assert venue.cancel_forms == []
    finally:
        valkey.stop()
    assert record["errors"] == [], record["errors"]
    [copy] = record["at_start"]["orders"]
    assert (copy["client_order_id"], copy["status"], copy["is_open"]) == (wire["client_order_id"], "CANCELED", False), copy
    [row] = node.rows()
    assert row["state"] == "canceled", row
    assert _executor_lines(record["log"], "CRITICAL") == [], record["log"][-3000:]
    assert _executor_lines(record["log"], "ERROR") == [], record["log"][-3000:]


def test_a_stale_copy_at_a_start_past_the_lookback_is_named_and_sent_no_cancel(tmp_path):
    """Past the lookback the library's start no longer reads Kraken's closed row, so the copy comes back open
    and Kraken lists no such order: the startup pass names the copy and cancels nothing, where a cancel would
    be refused `Unknown order` and page."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        node, wire, _first = _cancel_kraken_executed_in_silence(tmp_path, valkey)
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            venue.errors["CancelOrder"] = "EOrder:Unknown order"
            record = node.run(2, venue, data, exec_, window=PHASE2_WINDOW)
            assert venue.private_calls.count("CancelOrder") == 0, venue.private_calls
    finally:
        valkey.stop()
    assert record["errors"] == [], record["errors"]
    [copy] = record["at_end"]["orders"]
    assert (copy["client_order_id"], copy["status"], copy["is_open"]) == (wire["client_order_id"], "ACCEPTED", True), copy
    [stale] = _lines(record["log"], "its stale open copy stays in the Cache and no cancel is sent")
    assert f"restored order {wire['client_order_id']} is not listed at the venue" in stale, stale
    [row] = node.rows()
    assert row["state"] == "canceled", row
    assert _executor_lines(record["log"], "CRITICAL") == [], record["log"][-3000:]
    assert _executor_lines(record["log"], "ERROR") == [], record["log"][-3000:]


def _unacknowledged_submission(tmp_path: Path, plan_id: str, *, refused: bool) -> tuple[_Node, dict, dict, list]:
    """A node whose order Kraken took over REST and never acknowledged on the stream, past the executor's
    acknowledgement wait. Returns the node, the venue's stamps, the run's record and the cancels it sent."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        _one_plan(node, plan_id, "execute")
        wire: dict = {}
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_unanswered(venue, exec_, wire, new=False, cancel="answered")
            if refused:
                venue.errors["CancelOrder"] = "EOrder:Unknown order"
            record = node.run(1, venue, data, exec_, window=UNANSWERED_WINDOW)
            cancels = list(venue.cancel_forms)
            wire["cancel_calls"] = venue.private_calls.count("CancelOrder")
            wire["open_at_the_stop"] = sorted(venue.open_orders)
    finally:
        valkey.stop()
    return node, wire, record, cancels


def test_a_submission_kraken_never_acknowledged_is_cancelled_by_its_client_id_and_ends_revoked(tmp_path):
    node, wire, record, cancels = _unacknowledged_submission(tmp_path, "p-unacked", refused=False)

    assert record["errors"] == [], record["errors"]
    assert [form.get("cl_ord_id") for form in cancels] == [wire["cl_ord_id"]] and wire["open_at_the_stop"] == [], (cancels, wire)
    assert _own(record) == ["OrderInitialized", "OrderSubmitted", "OrderPendingCancel", "OrderAccepted", "OrderCanceled"], record[
        "own"
    ]
    [row] = node.rows()
    [intent] = node.intents()
    assert (row["state"], intent["outcome"], intent["reasons"]) == ("canceled", "revoked", ["no_venue_acknowledgement"]), (
        row,
        intent,
    )
    [line] = _lines(record["log"], "has no venue acknowledgement")
    assert (
        f"order {row['client_order_id']} has no venue acknowledgement " in line and "cancelling it by its client order id" in line
    )
    assert _executor_lines(record["log"], "CRITICAL") == [], record["log"][-3000:]
    assert _executor_lines(record["log"], "ERROR") == [], record["log"][-3000:]


def test_a_refused_cancel_of_an_unacknowledged_submission_pages_and_the_stop_raises_only_the_librarys_unresolved_ids(tmp_path):
    """Kraken refuses the cancel by client id, so the intent ends ambiguous at CRITICAL and the library still holds
    the submission unresolved at the stop: `node.run()` raises its one message, naming the order."""
    node, wire, record, cancels = _unacknowledged_submission(tmp_path, "p-refused", refused=True)

    [row] = node.rows()
    [intent] = node.intents()
    assert (wire["cancel_calls"], cancels) == (1, []), (wire, cancels)  # one cancel asked, and the venue took none
    assert (row["state"], intent["outcome"]) == ("submitting", "ambiguous"), (row, intent)
    assert intent["reasons"] == ["cancel rejected: EOrder:Unknown order"], intent
    critical = _executor_lines(record["log"], "CRITICAL")
    assert critical and f"cancel of {row['client_order_id']} was REJECTED by the venue (EOrder:Unknown order)" in critical[0], (
        critical
    )
    [raised] = record["errors"]
    unresolved = f'unresolved client order IDs ["{row["client_order_id"]}"]'
    assert raised == f"run raised RuntimeError: Submission recovery incomplete at shutdown: {unresolved}", raised


def test_an_adopted_orders_cancel_kraken_executed_in_silence_marks_its_row_ambiguous_at_warning_and_the_pass_settles_it(tmp_path):
    """A cold start adopts the previous process's resting order as an EXTERNAL copy matched to its ledger row,
    and the startup pass's cancel of it is executed without a frame: the timeout pages nobody, the row reads
    ambiguous until the pass reads the order closed at Kraken, and the copy stays open and stale."""
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        _one_plan(node, "p-adopted", "execute")
        wire: dict = {}
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            _script_unanswered(venue, exec_, wire, new=True, cancel="silent")
            record = node.run(1, venue, data, exec_, window=PHASE1_WINDOW)
            held = dict(venue.open_orders)
        assert record["errors"] == [] and list(held) == [wire["txid"]], (record["errors"], held)
        [row] = node.rows()
        assert row["state"] == "accepted", row
        valkey.kill()
        valkey.start()
        assert _keys(valkey.port) == []
        with _venue() as (venue, data, exec_):
            venue.balances = {"ZEUR": lb.balance("1000.00000000")}
            venue.open_orders.update(held)
            _script_unanswered_cancel(venue, exec_, wire, "silent")
            record = node.run(2, venue, data, exec_, window=UNANSWERED_WINDOW)
            assert venue.open_orders == {} and len(venue.cancel_forms) == 1, venue.cancel_forms
    finally:
        valkey.stop()
    assert record["errors"] == [], record["errors"]
    external = [{key: event[key] for key in ("type", "reconciliation")} for event in record["external"]]
    assert external[-2:] == [
        {"type": "OrderPendingCancel", "reconciliation": False},
        {"type": "OrderCancelRejected", "reconciliation": True},
    ], record["external"]
    [row] = node.rows()
    kinds = [(event["type"], event.get("reconciliation")) for event in row["events"]]
    assert ("OrderCancelRejected", True) in kinds and row["state"] == "canceled", row
    [copy] = record["at_end"]["orders"]
    assert (copy["strategy_id"], copy["status"], copy["is_open"]) == ("EXTERNAL", "ACCEPTED", True), copy
    assert _executor_lines(record["log"], "CRITICAL") == [], record["log"][-3000:]
    assert _executor_lines(record["log"], "ERROR") == [], record["log"][-3000:]
    reconciled = _lines(record["log"], "was reconciled, not received")
    rejected = record["external"][-1]["client_order_id"]
    assert reconciled and " WARNING zcrypto.engine.executor " in reconciled[0], record["log"][-3000:]
    assert f"OrderCancelRejected for {rejected} was reconciled, not received" in reconciled[0], reconciled
    [stale] = _lines(record["log"], "its stale open copy stays in the Cache and no cancel is sent")
    assert f"order {wire['txid']} is canceled at the venue" in stale, stale


# A pair whose base the wheel does not register at import.
_QQQZ = {"pair": "QQQZEUR", "symbol": "QQQZ/EUR", "instrument": "QQQZ/EUR.KRAKEN"}
_AAOIX = "AAOIxUSD"
_ACCOUNT = "trader-SHADOW-001:accounts:KRAKEN-001"
# A currency field's code, or a Money string's.
_CODES = re.compile(r'"\w*currency":"([^"]+)"|"-?[0-9.]+ ([A-Za-z]+)"')


def _orphan_listing() -> tuple[dict, dict]:
    basket = _basket_pairs()
    pairs = basket | {_QQQZ["pair"]: basket["ADAEUR"] | {"base": "QQQZ", "altname": "QQQZEUR", "wsname": _QQQZ["symbol"]}}
    tokenized = {_AAOIX: json.loads(TWO_KEYS_FIXTURE.read_text())["tokenized"][_AAOIX]}
    return pairs, tokenized


def _orphan_start(node: _Node, n: int, *, scan: bool = True, window: int = PHASE1_WINDOW, positions: dict | None = None) -> dict:
    pairs, tokenized = _orphan_listing()
    with _venue(pairs) as (venue, data, exec_):
        venue.tokenized_asset_pairs = tokenized
        venue.balances = {"ZEUR": lb.balance("1000.00000000"), "QQQY": lb.balance("5.00000000")}
        venue.positions.update(positions or {})
        return node.run(n, venue, data, exec_, window=window, orphan_scan=scan)


def _get(port: int, key: str) -> str | None:
    return _resp(port, ADMIN_USER, ADMIN_PASSWORD, "GET", key)


def _lost_load(key: str, code: str) -> str:
    return (
        "run raised RuntimeError: Failed to load persistent cache: failed to load Redis cache data: failed to restore "
        f"Redis cache key '{key}': Failed to convert value to target type: Unknown currency: {code}"
    )


def test_a_store_that_lost_the_currency_keys_of_a_pair_a_tokenized_asset_and_the_account_loads_and_the_start_writes_them(tmp_path):
    lost = {
        "AAOIx": "trader-SHADOW-001:instruments:AAOIx/USD.KRAKEN",
        "QQQY": _ACCOUNT,
        "QQQZ": f"trader-SHADOW-001:instruments:{_QQQZ['instrument']}",
    }
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        first = _orphan_start(node, 1)
        written = {code: _get(valkey.port, f"{CURRENCIES}{code}") for code in lost}
        variants = {next(iter(json.loads(_get(valkey.port, key)))) for key in _keys(valkey.port) if ":instruments:" in key}
        deleted = [_resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "DEL", f"{CURRENCIES}{code}") for code in lost]
        unscanned = _orphan_start(node, 2, scan=False)
        scanned = _orphan_start(node, 3)
        rewritten = {code: _get(valkey.port, f"{CURRENCIES}{code}") for code in lost}
        healed = _orphan_start(node, 4)
    finally:
        valkey.stop()

    assert (first["errors"], deleted) == ([], [1, 1, 1]), first["errors"]
    assert {code: json.loads(record) for code, record in written.items()} == {
        code: {"code": code, "precision": 8, "iso4217": 0, "name": code, "currency_type": "CRYPTO"} for code in lost
    }, f"{_BUMP}: the adapter no longer stores a code it does not know as the mint the scan registers: {written}"
    assert variants == set(INSTRUMENT_CURRENCY_FIELDS), (
        f"{_BUMP}: a listing of both AssetPairs classes no longer stores exactly the instrument variants the scan reads: "
        f"{sorted(variants)}"
    )
    assert unscanned["errors"] in [[_lost_load(key, code)] for code, key in lost.items()], unscanned["errors"]
    assert scanned["errors"] == [], f"{_BUMP}: a start that registers the lost codes no longer loads the store"
    assert (scanned["registered"], rewritten) == (sorted(lost), written), (
        f"{_BUMP}: the start no longer registers exactly the lost codes, or its connect no longer writes each key back "
        f"as the adapter first wrote it: {scanned['registered']}, {rewritten}"
    )
    registrations = [line.split(" - ", 1)[1] for line in _lines(scanned["log"], " WARNING ") if "orphan currency " in line]
    assert registrations == [
        f"orphan currency {code} registered at precision 8: the store holds no key for it and 1 stored record(s) name it, {key}"
        for code, key in sorted(lost.items())
    ]
    assert (healed["errors"], healed["registered"]) == ([], [])


def test_an_account_whose_currency_key_was_lost_fails_the_whole_load_on_the_account_without_the_scan(tmp_path):
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        first = _orphan_start(node, 1)
        shape = [_resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, word, _ACCOUNT) for word in ("TYPE", "LLEN")]
        rows = _resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "LRANGE", _ACCOUNT, "0", "-1")
        deleted = _resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "DEL", f"{CURRENCIES}QQQY")
        unscanned = _orphan_start(node, 2, scan=False)
    finally:
        valkey.stop()

    assert (first["errors"], deleted) == ([], 1), first["errors"]
    named = [
        (row["base_currency"], sorted(b["currency"] for b in row["balances"]), row["margins"]) for row in map(json.loads, rows)
    ]
    assert (shape, named) == (["list", 1], [(None, ["EUR", "QQQY"], [])]), (
        f"{_BUMP}: the stored account is no longer one list row naming its codes in the fields the scan reads: {shape}, {named}"
    )
    assert unscanned["errors"] == [_lost_load(_ACCOUNT, "QQQY")], (
        f"{_BUMP}: an account row naming a code the store lost no longer fails the whole load on the account key: "
        f"{unscanned['errors']}"
    )


def test_a_position_open_on_the_instrument_whose_currency_key_was_lost_is_restored_by_the_scanned_start(tmp_path):
    row = dict(lb.margin_position(_QQQZ["pair"], volume="0.50000000", time=time.time()), ordertxid=HAND_TXID, cost="75.00000")
    held = [(f"{_QQQZ['instrument']}-EXTERNAL", "EXTERNAL", "0.5")]
    valkey = _Valkey(tmp_path / "valkey")
    try:
        valkey.start()
        node = _Node(tmp_path / "node", valkey.port)
        first = _orphan_start(node, 1, window=PHASE2_WINDOW, positions={"THANDP-AAAAA-BBBBBB": row})
        # The position's replay reads the instrument record beside the instrument's own load, so the start without the
        # scan fails on whichever of the two reads fails first; `naming` also admits the order's key, which cannot fail:
        # an order decodes without its instrument.
        named: dict[str, set[str]] = {}
        naming = [f"trader-SHADOW-001:instruments:{_QQQZ['instrument']}"]
        for key in _keys(valkey.port):
            collection = key.split(":")[1]
            if collection in ("orders", "positions"):
                rows = "".join(_resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "LRANGE", key, "0", "-1"))
                named.setdefault(collection, set()).update(code for pair in _CODES.findall(rows) for code in pair if code)
                naming += [key] if "QQQZ" in rows else []
        deleted = _resp(valkey.port, ADMIN_USER, ADMIN_PASSWORD, "DEL", f"{CURRENCIES}QQQZ")
        unscanned = _orphan_start(node, 2, scan=False, window=PHASE2_WINDOW, positions={"THANDP-AAAAA-BBBBBB": row})
        scanned = _orphan_start(node, 3, window=PHASE2_WINDOW, positions={"THANDP-AAAAA-BBBBBB": row})
        rewritten = _get(valkey.port, f"{CURRENCIES}QQQZ")
    finally:
        valkey.stop()

    def open_held(record: dict) -> list[tuple]:
        return [(p["id"], p["strategy_id"], p["signed_qty"]) for p in record["at_start"]["positions"] if p["is_open"]]

    assert (first["errors"], open_held(first), deleted) == ([], held, 1), first["errors"]
    codes = set().union(*named.values())
    assert (sorted(named), bool(codes), codes <= {"QQQZ", "EUR"}) == (["orders", "positions"], True, True), named
    assert unscanned["errors"] in [[_lost_load(key, "QQQZ")] for key in naming], unscanned["errors"]
    assert scanned["errors"] == [], (
        f"{_BUMP}: a start over a position open on the instrument whose currency key was lost no longer loads once the "
        "code is registered"
    )
    assert (scanned["registered"], open_held(scanned), rewritten is not None) == (["QQQZ"], held, True)
    assert _restore_lines(scanned["log"]) == [
        "0 order(s), 1 position(s) restored",
        f"position {_QQQZ['instrument']} 0.5 @ 150 (EXTERNAL)",
    ]
