// Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
// Spawned by the parent with: node --experimental-wasm-jspi child.mjs
// Loads Pyodide, connects to the parent's WS bridge, runs the user's Python extension as WASM.
// Dependency-free: Node's built-in WebSocket + Pyodide loaded from a bundled (or node_modules) path.

import * as fs from "node:fs";
import * as path from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));

// Pyodide: bundled (packaged .ablx -> ./pyodide/pyodide.mjs) or node_modules (dev).
const bundledPyodide = path.join(HERE, "pyodide", "pyodide.mjs");
const isPackaged = fs.existsSync(bundledPyodide);
const { loadPyodide } = isPackaged
  ? await import(pathToFileURL(bundledPyodide).href)
  : await import("pyodide");

// SDK + user code: bundled next to child (packaged) or read from the repo (dev).
const PKG = isPackaged ? path.join(HERE, "ableton_extensions") : path.resolve(HERE, "..", "python", "ableton_extensions");
const USER_EXT = process.env.ABLETON_EXT_USER || path.join(HERE, "user_ext.py");
const BRIDGE = process.env.ABLETON_EXT_BRIDGE || "ws://127.0.0.1:17890";

if (!fs.existsSync(USER_EXT)) { console.error("[child] no user extension at", USER_EXT); process.exit(1); }

// ---- connect to the parent (built-in WebSocket) ----
const ws = new WebSocket(BRIDGE);
const pending = new Map();
let seq = 0;
const eventQ = [];
let eventWaiter = null;
let onWelcome;
const welcome = new Promise((r) => { onWelcome = r; });

ws.addEventListener("message", (e) => {
  const f = JSON.parse(e.data);
  if (f.kind === "welcome") { onWelcome(f); return; }
  if (f.kind === "result" || f.kind === "error") {
    const p = pending.get(f.id);
    if (!p) return;
    pending.delete(f.id);
    if (f.kind === "error") p.reject(new Error(f.error));
    else p.resolve(JSON.stringify(f.value ?? null));
  } else if (f.kind === "event") {
    const ev = JSON.stringify({ commandId: f.commandId, args: f.args ?? [] });
    if (eventWaiter) { eventWaiter(ev); eventWaiter = null; } else eventQ.push(ev);
  }
});
await new Promise((res, rej) => {
  ws.addEventListener("open", res, { once: true });
  ws.addEventListener("error", rej, { once: true });
});
const hello = { kind: "hello", pythonSdk: "pyodide", apiVersion: "1.0.0" };
if (process.env.ABLETON_EXT_TOKEN) hello.token = process.env.ABLETON_EXT_TOKEN;
ws.send(JSON.stringify(hello));
await welcome;

globalThis.callHost = (method, argsJson) => {
  const id = ++seq;
  return new Promise((resolve, reject) => {
    pending.set(id, { resolve, reject });
    ws.send(JSON.stringify({ id, kind: "call", method, args: JSON.parse(argsJson) }));
  });
};
globalThis.nextEvent = () => new Promise((resolve) => {
  if (eventQ.length) resolve(eventQ.shift()); else eventWaiter = resolve;
});

// ---- boot Pyodide + load the SDK and the user extension ----
const py = await loadPyodide(isPackaged ? { indexURL: path.join(HERE, "pyodide") + path.sep } : {});
py.FS.mkdir("/pkg");
py.FS.mkdir("/pkg/ableton_extensions");
for (const f of ["__init__.py", "_transport.py", "types.py", "model.py", "transaction.py", "framework.py"]) {
  py.FS.writeFile(`/pkg/ableton_extensions/${f}`, fs.readFileSync(path.join(PKG, f)));
}
py.FS.writeFile("/pkg/websocket.py", "def create_connection(*a, **k):\n    raise RuntimeError('stub')\n");
py.FS.writeFile("/pkg/user_ext.py", fs.readFileSync(USER_EXT));

// sibling assets (e.g. modal .html) -> next to user_ext.py so Path(__file__).parent finds them
const assetDir = isPackaged ? path.join(HERE, "assets") : path.dirname(USER_EXT);
if (fs.existsSync(assetDir)) {
  for (const f of fs.readdirSync(assetDir)) {
    if (/\.(html|css)$/i.test(f)) py.FS.writeFile(`/pkg/${f}`, fs.readFileSync(path.join(assetDir, f)));
  }
}

const BOOTSTRAP = `
import json, sys, importlib.util
sys.path.insert(0, "/pkg")
import js
from pyodide.ffi import run_sync
from ableton_extensions._transport import _is_getter
from ableton_extensions.model import Application
from ableton_extensions.framework import Extension, Ui, Resources, Environment

class PyoT:
    def __init__(self):
        self._obj_cache = {}; self._txn = None; self._event_handler = None
    def call(self, method, *args, timeout=30):
        if self._txn is not None and not method.startswith("bridge.") and not _is_getter(method):
            self._txn.append({"method": method, "args": list(args)}); return None
        return json.loads(run_sync(js.callHost(method, json.dumps(list(args)))))
    def begin_txn(self): self._txn = []
    def end_txn(self):
        ops = self._txn; self._txn = None
        return self.call("bridge.runTransaction", ops, timeout=120) if ops else []
    def abort_txn(self): self._txn = None
    def set_event_handler(self, fn): self._event_handler = fn
    def set_reconnect_handler(self, fn): pass
    def add_cancel_handler(self, *a): pass
    def remove_cancel_handler(self, *a): pass
    def close(self): pass

spec = importlib.util.spec_from_file_location("user_ext", "/pkg/user_ext.py")
mod = importlib.util.module_from_spec(spec); spec.loader.exec_module(mod)
app = next(v for v in vars(mod).values() if isinstance(v, Extension))

t = PyoT()
app._t = t
app._app = Application(t, t.call("dataModel.getRoot"))
app._ui = Ui(t); app._resources = Resources(t); app._environment = Environment(t)
t.set_event_handler(app._on_event)
app._register_all()
print(f"[{app.name}] running in Pyodide/WASM. {len(app._menu)} action(s): {[m[1] for m in app._menu]}")

while True:
    ev = json.loads(run_sync(js.nextEvent()))
    try:
        app._on_event(ev["commandId"], ev["args"])
    except Exception as e:
        print("[handler error]", repr(e))
`;

try {
  await py.runPythonAsync(BOOTSTRAP);
} catch (e) {
  console.error("[child] FAILED:\n" + String(e).split("\n").slice(0, 25).join("\n"));
  try { ws.close(); } catch {}
  process.exit(1);
}
