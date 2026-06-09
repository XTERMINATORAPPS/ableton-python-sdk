# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""The developer-facing framework: the `Extension` app, decorators, services, and run loop."""

from __future__ import annotations

import json
import os
import re
import threading
import time
import urllib.parse
from html import escape
from typing import Callable, Optional

from ._transport import DEFAULT_URL, SUPPORTED_API, Transport
from .model import Application, ClipSlot, SCOPE_CLASS, get_object_from_handle
from .transaction import Transaction
from .types import AbletonError, ArrangementSelection, ClipSlotSelection


# ---- services ----

# Injected into raw-HTML modals so authors call send(value) without any postMessage plumbing.
_BRIDGE_JS = (
    "<script>function send(v){var m={method:'close_and_send',params:[String(v)]};"
    "if(window.webkit&&window.webkit.messageHandlers&&window.webkit.messageHandlers.live)"
    "window.webkit.messageHandlers.live.postMessage(m);"
    "else if(window.chrome&&window.chrome.webview)window.chrome.webview.postMessage(m);}</script>"
)
_DIALOG_CSS = (
    "<style>body{background:#363636;color:#cfcfcf;font:13px sans-serif;padding:16px;margin:0}"
    ".msg{margin-bottom:12px}input,select{width:100%;box-sizing:border-box;background:#1e1e1e;"
    "color:#eee;border:1px solid #0b0b0b;padding:7px;font:inherit}.row{margin-top:14px;display:flex;"
    "gap:8px;justify-content:flex-end}button{font:inherit;padding:6px 16px;cursor:pointer;color:#eee;"
    "background:#5a5a5a;border:1px solid #0b0b0b;border-radius:3px}"
    "button.primary{background:#ff9d33;color:#1a1206}</style>"
)
_CANCEL = "send(JSON.stringify({ok:false}))"


class Ui:
    def __init__(self, t: Transport) -> None:
        self._t = t

    def modal(self, html_or_url: str, width: int = 360, height: int = 240, timeout: float = 600) -> str:
        """Show a modal webview. Pass raw HTML or a file:/https:/localhost URL. For raw HTML, a
        `send(value)` function is injected for you (no postMessage plumbing) -- call it to close the
        dialog and return `value`. Returns the single string the dialog sends."""
        url = html_or_url
        head = html_or_url.lstrip()[:16].lower()
        if head.startswith("<") and "://" not in head:
            url = "data:text/html," + urllib.parse.quote(_BRIDGE_JS + html_or_url)
        return self._t.call("ui.showModalDialog", url, width, height, timeout=timeout)

    def _dialog(self, body: str, width: int, height: int) -> dict:
        raw = self.modal(f"<!doctype html><meta charset='utf-8'>{_DIALOG_CSS}<body>{body}</body>", width, height)
        try:
            return json.loads(raw) if raw else {"ok": False}
        except Exception:  # noqa: BLE001
            return {"ok": False}

    def prompt(self, label: str, default: str = "", width: int = 340, height: int = 150) -> Optional[str]:
        """Ask for a line of text. Returns the string, or None if cancelled. No HTML required."""
        body = (
            f"<div class='msg'>{escape(label)}</div>"
            f"<input id='v' value=\"{escape(default, quote=True)}\" autofocus onkeydown=\"if(event.key==='Enter')ok()\">"
            f"<div class='row'><button onclick=\"{_CANCEL}\">Cancel</button>"
            "<button class='primary' onclick='ok()'>OK</button></div>"
            "<script>function ok(){send(JSON.stringify({ok:true,value:document.getElementById('v').value}))}</script>"
        )
        r = self._dialog(body, width, height)
        return r.get("value") if r.get("ok") else None

    def confirm(self, message: str, width: int = 340, height: int = 140) -> bool:
        """Ask a yes/no question. Returns True if confirmed. No HTML required."""
        body = (
            f"<div class='msg'>{escape(message)}</div>"
            f"<div class='row'><button onclick=\"{_CANCEL}\">Cancel</button>"
            "<button class='primary' onclick=\"send(JSON.stringify({ok:true}))\">OK</button></div>"
        )
        return bool(self._dialog(body, width, height).get("ok"))

    def choose(self, label: str, options, width: int = 340, height: int = 160) -> Optional[str]:
        """Pick one of `options` from a dropdown. Returns the choice, or None if cancelled."""
        opts = "".join(f"<option>{escape(str(o))}</option>" for o in options)
        body = (
            f"<div class='msg'>{escape(label)}</div><select id='v' autofocus>{opts}</select>"
            f"<div class='row'><button onclick=\"{_CANCEL}\">Cancel</button>"
            "<button class='primary' onclick=\"send(JSON.stringify({ok:true,value:document.getElementById('v').value}))\">OK</button></div>"
        )
        r = self._dialog(body, width, height)
        return r.get("value") if r.get("ok") else None

    def progress(self, text: str, fn: Callable, progress: float = 0):
        """Show a native progress dialog while `fn(update, abort)` runs.

        `update(text, progress)` changes the bar (progress 0-100); `abort` is a threading.Event
        set if the user cancels. The dialog closes when `fn` returns. Returns whatever `fn` returns.
        """
        opened = self._t.call("bridge.openProgress", text, progress, timeout=30)
        dialog_id = opened["dialogId"]
        abort = threading.Event()
        self._t.add_cancel_handler(dialog_id, abort.set)

        def update(message: str, value: Optional[float] = None):
            self._t.call("bridge.updateProgress", dialog_id, message, value, timeout=30)

        try:
            return fn(update, abort)
        finally:
            try:
                self._t.call("bridge.closeProgress", dialog_id, timeout=30)
            except Exception:  # noqa: BLE001
                pass
            self._t.remove_cancel_handler(dialog_id)


class Resources:
    def __init__(self, t: Transport) -> None:
        self._t = t

    def render_pre_fx_audio(self, track, start_time: float, end_time: float, timeout: float = 600) -> str:
        """Render an arrangement audio track's pre-FX audio to a WAV; returns the path."""
        return self._t.call(
            "resources.renderPreFxAudio", track._h, {"startTime": start_time, "endTime": end_time}, timeout=timeout
        )

    def import_into_project(self, file_path: str, timeout: float = 120) -> str:
        return self._t.call("resources.importIntoProject", file_path, timeout=timeout)


class Environment:
    def __init__(self, t: Transport) -> None:
        self._t = t

    @property
    def storage_directory(self) -> Optional[str]:
        return self._t.call("environment.storageDirectory")

    @property
    def temp_directory(self) -> Optional[str]:
        return self._t.call("environment.tempDirectory")

    @property
    def language(self) -> Optional[str]:
        return self._t.call("environment.language")


# ---- the app ----

class Extension:
    def __init__(self, name: str, author: str = "", version: str = "0.0.1",
                 api_version: str = SUPPORTED_API, url: str = DEFAULT_URL) -> None:
        self.name = name
        self.author = author
        self.version = version
        self._api = api_version
        self._url = os.environ.get("ABLETON_EXT_BRIDGE", url)
        self._t: Optional[Transport] = None
        self._app: Optional[Application] = None
        self._ui: Optional[Ui] = None
        self._resources: Optional[Resources] = None
        self._environment: Optional[Environment] = None
        self._handlers: dict = {}      # commandId -> (fn, scope_or_None)
        self._menu: list = []          # (scope, title, commandId)
        self._safe = re.sub(r"\W+", "_", name).strip("_").lower() or "ext"

    # ---- decorators ----

    def command(self, command_id: str):
        def deco(fn):
            self._handlers[command_id] = (fn, None)
            return fn
        return deco

    def context_menu(self, scope: str, title: str):
        def deco(fn):
            command_id = f"{self._safe}.{fn.__name__}"
            self._handlers[command_id] = (fn, scope)
            self._menu.append((scope, title, command_id))
            return fn
        return deco

    on_selection = context_menu  # same mechanism; use with a selection scope

    # ---- services ----

    @property
    def song(self):
        return self._app.song

    @property
    def ui(self) -> Ui:
        return self._ui

    @property
    def resources(self) -> Resources:
        return self._resources

    @property
    def environment(self) -> Environment:
        return self._environment

    @property
    def transport(self) -> Transport:
        return self._t

    def get_object_from_handle(self, handle, expected=None):
        return get_object_from_handle(self._t, handle, expected)

    def transaction(self) -> Transaction:
        return Transaction(self._t)

    def execute(self, command_id: str, *args) -> None:
        """Invoke a registered handler locally (no host round-trip)."""
        entry = self._handlers.get(command_id)
        if entry:
            entry[0](*args)

    # ---- internals ----

    def _resolve_arg(self, scope, args):
        if scope is None:
            return tuple(args)
        if scope.endswith("ArrangementSelection"):
            sel = args[0]
            lanes = [get_object_from_handle(self._t, h) for h in sel.get("selected_lanes", [])]
            return (ArrangementSelection(sel["time_selection_start"], sel["time_selection_end"], lanes),)
        if scope == "ClipSlotSelection":
            sel = args[0]
            slots = [get_object_from_handle(self._t, h, ClipSlot) for h in sel.get("selected_clip_slots", [])]
            return (ClipSlotSelection(slots),)
        return (get_object_from_handle(self._t, args[0], SCOPE_CLASS.get(scope)),)

    def _on_event(self, command_id, args):
        entry = self._handlers.get(command_id)
        if not entry:
            return
        fn, scope = entry
        fn(*self._resolve_arg(scope, args))

    def _register_all(self):
        for command_id in self._handlers:
            self._t.call("bridge.registerCommand", command_id)
        for scope, title, command_id in self._menu:
            self._t.call("bridge.registerContextMenuAction", scope, title, command_id)

    def run(self) -> None:
        try:
            self._t = Transport(self._url, self._api)
        except Exception as exc:  # noqa: BLE001
            raise AbletonError(
                f"Could not connect to the Bridge at {self._url}. "
                f"Is Live open with the Bridge running (npm start) and Developer Mode on? ({exc})"
            ) from exc

        root = self._t.call("dataModel.getRoot")
        self._app = Application(self._t, root)
        self._ui = Ui(self._t)
        self._resources = Resources(self._t)
        self._environment = Environment(self._t)
        self._t.set_event_handler(self._on_event)
        self._t.set_reconnect_handler(self._register_all)
        self._register_all()
        print(f"[{self.name}] connected to bridge {self._t.welcome.get('bridge')}. "
              f"{len(self._menu)} menu action(s) registered. Ctrl+C to stop.")
        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            print(f"\n[{self.name}] stopping.")
        finally:
            self._t.close()
