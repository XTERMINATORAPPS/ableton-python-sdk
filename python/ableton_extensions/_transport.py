# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Threaded WebSocket RPC client for the Bridge.

A background reader routes result/error frames to waiting calls (by id) and pushes `event`
frames (command/menu invocations) onto a queue consumed by a worker thread. Supports a sync
`call()`, transaction buffering, heartbeat, and auto-reconnect.
"""

from __future__ import annotations

import itertools
import json
import queue
import threading
import time
from typing import Any, Callable, Optional

from websocket import create_connection

from .types import (
    BridgeConnectionError,
    BridgeTimeoutError,
    classify_error,
)

PY_SDK_VERSION = "0.0.4"
DEFAULT_URL = "ws://127.0.0.1:17890"
SUPPORTED_API = "1.0.0"


def bigint(n: int) -> dict:
    """Wrap a Python int as a JS bigint for the wire."""
    return {"$b": str(int(n))}


def unwrap_bigint(value: Any) -> Any:
    """Decode {"$b": "<decimal>"} -> int, recursively (for scalar results)."""
    if isinstance(value, dict):
        if set(value.keys()) == {"$b"}:
            return int(value["$b"])
        return {k: unwrap_bigint(v) for k, v in value.items()}
    if isinstance(value, list):
        return [unwrap_bigint(v) for v in value]
    return value


def _is_getter(method: str) -> bool:
    fn = method.split(".", 1)[1] if "." in method else method
    return "Get" in fn or fn.startswith("get")


class _Pending:
    __slots__ = ("event", "value", "error")

    def __init__(self) -> None:
        self.event = threading.Event()
        self.value: Any = None
        self.error: Optional[str] = None


class Transport:
    def __init__(self, url: str = DEFAULT_URL, api_version: str = SUPPORTED_API) -> None:
        self._url = url
        self._api = api_version
        self._ids = itertools.count(1)
        self._pending: dict[int, _Pending] = {}
        self._pending_lock = threading.Lock()
        self._send_lock = threading.Lock()
        self._reconnect_lock = threading.Lock()
        self._txn_local = threading.local()
        self._event_handler: Optional[Callable[[str, list], None]] = None
        self._reconnect_handler: Optional[Callable[[], None]] = None
        self._cancel_handlers: dict = {}
        self._events: "queue.Queue" = queue.Queue()
        self._closed = False
        self._ws = None
        self.welcome: dict = {}
        self.host_api_version: Optional[str] = None
        self._obj_cache: dict = {}
        self._connect()
        self._start_threads()

    # ---- connection ----

    def _connect(self) -> None:
        self._ws = create_connection(self._url, enable_multithread=True)
        hello = {"kind": "hello", "pythonSdk": PY_SDK_VERSION, "apiVersion": self._api}
        self._ws.send(json.dumps(hello))
        self.welcome = json.loads(self._ws.recv())
        if isinstance(self.welcome, dict) and self.welcome.get("error"):
            raise BridgeConnectionError(f"Bridge rejected the connection: {self.welcome['error']}.")
        if not isinstance(self.welcome, dict) or "bridge" not in self.welcome:
            raise BridgeConnectionError("Handshake failed - not an Ableton Python Bridge.")
        self.host_api_version = self.welcome.get("hostApiVersion")
        if self.host_api_version is not None and self._api != self.host_api_version:
            # refuse a hard API mismatch
            raise BridgeConnectionError(
                f"API version mismatch: SDK wants {self._api}, host offers {self.host_api_version}."
            )

    def _start_threads(self) -> None:
        threading.Thread(target=self._read_loop, daemon=True).start()
        threading.Thread(target=self._event_loop, daemon=True).start()
        threading.Thread(target=self._heartbeat_loop, daemon=True).start()

    def _read_loop(self) -> None:
        while not self._closed:
            try:
                raw = self._ws.recv()
            except Exception:
                if not self._closed:
                    self._handle_disconnect()
                continue
            if not raw:
                continue
            try:
                frame = json.loads(raw)
            except Exception:
                continue
            kind = frame.get("kind")
            if kind == "result" or kind == "error":
                with self._pending_lock:
                    p = self._pending.pop(frame.get("id"), None)
                if p is not None:
                    if kind == "error":
                        p.error = frame.get("error", "error")
                    else:
                        p.value = frame.get("value")
                    p.event.set()
            elif kind == "event":
                self._events.put((frame.get("commandId"), frame.get("args", [])))

    def _event_loop(self) -> None:
        while not self._closed:
            try:
                command_id, args = self._events.get(timeout=0.5)
            except queue.Empty:
                continue
            if command_id == "__progress_cancelled__":
                handler = self._cancel_handlers.get(args[0] if args else None)
                if handler is not None:
                    try:
                        handler()
                    except Exception:  # noqa: BLE001
                        pass
                continue
            handler = self._event_handler
            if handler is not None:
                # thread per event so a slow handler can't block the others
                threading.Thread(target=self._dispatch_event, args=(handler, command_id, args), daemon=True).start()

    @staticmethod
    def _dispatch_event(handler, command_id, args) -> None:
        try:
            handler(command_id, args)
        except Exception as exc:  # noqa: BLE001
            print(f"[ableton] handler error for {command_id}: {exc}")

    def _heartbeat_loop(self) -> None:
        while not self._closed:
            time.sleep(15)
            if self._closed:
                return
            try:
                self.call("bridge.ping", timeout=10)
            except Exception:
                if not self._closed:
                    self._handle_disconnect()

    def _handle_disconnect(self) -> None:
        if self._closed:
            return
        # only one thread reconnects; a second caller blocks until it's done, then resumes
        if not self._reconnect_lock.acquire(blocking=False):
            self._reconnect_lock.acquire()
            self._reconnect_lock.release()
            return
        try:
            with self._pending_lock:
                for p in self._pending.values():
                    p.error = "disconnected"
                    p.event.set()
                self._pending.clear()
            self._obj_cache.clear()
            delay = 1.0
            while not self._closed:
                try:
                    try:
                        self._ws.close()
                    except Exception:
                        pass
                    self._connect()
                    print("[ableton] reconnected to bridge")
                    # re-register on a separate thread (it makes blocking calls the read loop must answer)
                    if self._reconnect_handler is not None:
                        threading.Thread(target=self._safe_reconnect, daemon=True).start()
                    return
                except Exception:
                    time.sleep(delay)
                    delay = min(delay * 2, 10.0)
        finally:
            self._reconnect_lock.release()

    def _safe_reconnect(self) -> None:
        try:
            self._reconnect_handler()
        except Exception as exc:  # noqa: BLE001
            print("[ableton] re-register failed:", exc)

    # ---- calls ----

    def call(self, method: str, *args: Any, timeout: float = 30.0) -> Any:
        txn = getattr(self._txn_local, "txn", None)
        if txn is not None and not method.startswith("bridge.") and not _is_getter(method):
            txn.append({"method": method, "args": list(args)})
            return None
        p = _Pending()
        msg_id = next(self._ids)
        with self._pending_lock:
            self._pending[msg_id] = p
        try:
            with self._send_lock:
                self._ws.send(json.dumps({"id": msg_id, "kind": "call", "method": method, "args": list(args)}))
        except Exception as exc:
            with self._pending_lock:
                self._pending.pop(msg_id, None)
            raise BridgeConnectionError(f"{method}: send failed: {exc}") from exc
        if not p.event.wait(timeout):
            with self._pending_lock:
                self._pending.pop(msg_id, None)
            raise BridgeTimeoutError(f"{method}: timed out after {timeout}s")
        if p.error is not None:
            raise classify_error(f"{method}: {p.error}")
        return p.value

    # ---- progress-dialog cancellation handlers ----

    def add_cancel_handler(self, dialog_id, fn) -> None:
        self._cancel_handlers[dialog_id] = fn

    def remove_cancel_handler(self, dialog_id) -> None:
        self._cancel_handlers.pop(dialog_id, None)

    # ---- transactions ----

    def begin_txn(self) -> None:
        self._txn_local.txn = []

    def end_txn(self) -> Any:
        ops = getattr(self._txn_local, "txn", None)
        self._txn_local.txn = None
        if ops:
            return self.call("bridge.runTransaction", ops, timeout=120)
        return []

    def abort_txn(self) -> None:
        self._txn_local.txn = None

    # ---- wiring ----

    def set_event_handler(self, fn: Callable[[str, list], None]) -> None:
        self._event_handler = fn

    def set_reconnect_handler(self, fn: Callable[[], None]) -> None:
        self._reconnect_handler = fn

    def close(self) -> None:
        self._closed = True
        try:
            self._ws.close()
        except Exception:
            pass
