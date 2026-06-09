// Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
// WebSocket RPC server. Commands are namespaced per connection (c<id>::<cmd>) and events route
// back to the owning socket.

import { WebSocketServer, WebSocket } from "ws";
import { encode, decode } from "./marshal.js";

export const BRIDGE_VERSION = "0.0.4";
export const PORT = 17890;
const DEBUG = true;

const CALLBACK_METHODS = new Set<string>([
  "dataModel.trackCreateTakeLane", "dataModel.trackCreateMidiClip", "dataModel.trackCreateAudioClip",
  "dataModel.trackInsertDevice", "dataModel.trackDeleteDevice", "dataModel.trackDuplicateDevice",
  "dataModel.trackDeleteClip", "dataModel.trackClearClipsInRange", "dataModel.clipslotDeleteClip",
  "dataModel.clipslotCreateMidiClip", "dataModel.clipslotCreateAudioClip", "dataModel.takelaneCreateMidiClip",
  "dataModel.takelaneCreateAudioClip", "dataModel.simplerReplaceSample", "dataModel.chainInsertDevice",
  "dataModel.chainDeleteDevice", "dataModel.chainDuplicateDevice", "dataModel.rackdeviceInsertChain",
  "dataModel.songCreateScene", "dataModel.songCreateMidiTrack", "dataModel.songCreateAudioTrack",
  "dataModel.songDeleteTrack", "dataModel.songDeleteScene", "dataModel.songDuplicateTrack",
  "dataModel.songDuplicateScene", "dataModel.songCreateCuePoint", "dataModel.songDeleteCuePoint",
  "dataModel.deviceParameterGetInternalValue", "dataModel.deviceParameterSetInternalValue",
  "resources.renderPreFxAudio", "resources.importIntoProject", "ui.showModalDialog",
]);

type Fn = (...args: unknown[]) => unknown;
type RawApi = Record<string, Record<string, Fn>>;

const registeredCommands = new Set<string>(); // host command ids registered (namespaced)
let clientSeq = 0;

function splitMethod(method: string): [string, string] {
  const dot = method.indexOf(".");
  return [method.slice(0, dot), method.slice(dot + 1)];
}

function runOp(api: RawApi, op: { method: string; args?: unknown[] }): Promise<unknown> {
  const [mod, fn] = splitMethod(op.method);
  const target = api[mod];
  if (!target || typeof target[fn] !== "function") return Promise.reject(new Error(`unknown method "${op.method}"`));
  const args = (op.args ?? []).map(decode);
  if (CALLBACK_METHODS.has(op.method)) return new Promise((res, rej) => target[fn](...args, res, rej));
  return Promise.resolve(target[fn](...args));
}

interface ProgressDialog { update: (o: { text: string; progress?: number }, cb?: () => void) => void; close: (cb?: () => void) => void; }

export interface ServerOptions {
  /** Port to bind. 0 = OS-assigned (used by the embedded/packaged build). Default: PORT (dev). */
  port?: number;
  /** If set, a client's `hello` must carry a matching `token` or it is rejected. Default: open (dev). */
  token?: string | null;
  /** Called once the server is listening, with the actually-bound port (needed when port = 0). */
  onReady?: (port: number) => void;
}

export function startServer(api: RawApi, hostApiVersion = "1.0.0", opts: ServerOptions = {}): WebSocketServer {
  const bindPort = opts.port ?? PORT;
  const token = opts.token ?? null;
  const wss = new WebSocketServer({ host: "127.0.0.1", port: bindPort });
  wss.on("listening", () => {
    const addr = wss.address();
    const actual = typeof addr === "object" && addr ? addr.port : bindPort;
    console.log(`[bridge] listening on ws://127.0.0.1:${actual}`);
    opts.onReady?.(actual);
  });
  wss.on("error", (err) => console.error("[bridge] server error:", err));

  wss.on("connection", (ws: WebSocket) => {
    const clientId = ++clientSeq;
    console.log(`[bridge] client ${clientId} connected`);
    const ns = (cid: string) => `c${clientId}::${cid}`;
    const unregisters: Array<(cb: () => void) => void> = [];
    const progressDialogs = new Map<number, ProgressDialog>();
    let progressSeq = 0;

    const reply = (obj: unknown) => { try { ws.send(JSON.stringify(obj)); } catch { /* gone */ } };
    const emit = (commandId: string, args: unknown[]) => {
      if (ws.readyState === WebSocket.OPEN) { try { ws.send(JSON.stringify({ kind: "event", commandId, args: encode(args) })); } catch { /* */ } }
    };

    ws.on("message", (raw) => {
      let frame: { kind?: string; id?: number; method?: string; args?: unknown[]; token?: string };
      try { frame = JSON.parse(raw.toString()); } catch { return; }

      if (frame.kind === "hello") {
        // Packaged build: reject any client that doesn't present the per-activation token.
        if (token !== null && frame.token !== token) {
          console.log(`[bridge] client ${clientId} rejected (bad token)`);
          reply({ kind: "welcome", error: "unauthorized" });
          ws.close();
          return;
        }
        reply({ kind: "welcome", bridge: BRIDGE_VERSION, hostApiVersion });
        return;
      }
      if (frame.kind !== "call") return;

      const { id, method, args } = frame;
      const m = String(method);
      if (DEBUG) console.log(`[bridge] ${clientId} -> ${m}`);
      const a = args ?? [];

      try {
        if (m === "bridge.ping") { reply({ id, kind: "result", value: "pong" }); return; }

        if (m === "bridge.registerCommand") {
          const cid = String(a[0]); const host = ns(cid);
          if (!registeredCommands.has(host)) {
            registeredCommands.add(host);
            api.commands.registerCommand(host, (...cmdArgs: unknown[]) => emit(cid, cmdArgs));
          }
          reply({ id, kind: "result", value: null });
          return;
        }

        if (m === "commands.executeCommand") {
          // Namespace the id the same way registerCommand does, so a client fires its OWN command.
          const [cid, ...rest] = a as [string, ...unknown[]];
          api.commands.executeCommand(ns(String(cid)), ...rest.map(decode));
          reply({ id, kind: "result", value: null });
          return;
        }

        if (m === "bridge.registerContextMenuAction") {
          const [scope, title, cid] = a as [string, string, string];
          api.ui.registerContextMenuAction(scope, title, ns(cid), (unregister: (cb: () => void) => void) => {
            unregisters.push(unregister);
            reply({ id, kind: "result", value: null });
          });
          return;
        }

        if (m === "bridge.runTransaction") {
          const ops = (a[0] ?? []) as Array<{ method: string; args?: unknown[] }>;
          const out = api.dataModel.withinTransaction(() => Promise.all(ops.map((op) => runOp(api, op)))) as Promise<unknown[]>;
          Promise.resolve(out)
            .then((results) => reply({ id, kind: "result", value: encode(results) }))
            .catch((err) => reply({ id, kind: "error", error: err instanceof Error ? err.message : String(err) }));
          return;
        }

        if (m === "bridge.openProgress") {
          const [text, progress] = a as [string, number];
          let did = -1;
          api.ui.showProgressDialog(
            { text, progress },
            (dialog: ProgressDialog) => { did = ++progressSeq; progressDialogs.set(did, dialog); reply({ id, kind: "result", value: { dialogId: did } }); },
            () => { if (did >= 0) { emit("__progress_cancelled__", [did]); progressDialogs.delete(did); } },
          );
          return;
        }
        if (m === "bridge.updateProgress") {
          const [did, text, progress] = a as [number, string, number];
          const d = progressDialogs.get(did);
          if (d) d.update({ text, progress }, () => reply({ id, kind: "result", value: null }));
          else reply({ id, kind: "result", value: null });
          return;
        }
        if (m === "bridge.closeProgress") {
          const [did] = a as [number];
          const d = progressDialogs.get(did);
          if (d) { progressDialogs.delete(did); d.close(() => reply({ id, kind: "result", value: null })); }
          else reply({ id, kind: "result", value: null });
          return;
        }

        // ---- generic dispatch ----
        const [mod, fn] = splitMethod(m);
        const target = api[mod];
        if (!target) throw new Error(`unknown module "${mod}"`);
        if (typeof target[fn] !== "function") {
          reply({ id, kind: "result", value: encode((target as Record<string, unknown>)[fn] ?? null) });
          return;
        }
        const decodedArgs = a.map(decode) as unknown[];
        const isCallback = CALLBACK_METHODS.has(m);
        // dataModel mutations only commit inside a transaction; reads ("get") and resources/ui run directly.
        const needsTxn = mod === "dataModel" && (isCallback || !/get/i.test(fn));

        if (isCallback) {
          let settled = false;
          const onResult = (value?: unknown) => { if (settled) return; settled = true; if (DEBUG) console.log(`[bridge] ${clientId} <- ${m} ok`); reply({ id, kind: "result", value: encode(value ?? null) }); };
          const onError = (err?: unknown) => { if (settled) return; settled = true; if (DEBUG) console.log(`[bridge] ${clientId} <- ${m} ERROR`, err); reply({ id, kind: "error", error: err ? String(err) : "operation failed" }); };
          if (needsTxn) api.dataModel.withinTransaction(() => target[fn](...decodedArgs, onResult, onError));
          else target[fn](...decodedArgs, onResult, onError);
        } else if (needsTxn) {
          let ret: unknown;
          api.dataModel.withinTransaction(() => { ret = target[fn](...decodedArgs); });
          reply({ id, kind: "result", value: encode(ret ?? null) });
        } else {
          reply({ id, kind: "result", value: encode(target[fn](...decodedArgs)) });
        }
      } catch (err) {
        if (DEBUG) console.log(`[bridge] ${clientId} !! ${m} threw`, err);
        reply({ id, kind: "error", error: err instanceof Error ? err.message : String(err) });
      }
    });

    ws.on("close", () => {
      console.log(`[bridge] client ${clientId} disconnected - cleaning up`);
      for (const unreg of unregisters) { try { unreg(() => {}); } catch { /* */ } }
      for (const d of progressDialogs.values()) { try { d.close(() => {}); } catch { /* */ } }
      progressDialogs.clear();
    });
    ws.on("error", (err) => console.error("[bridge] socket error:", err));
  });

  return wss;
}
