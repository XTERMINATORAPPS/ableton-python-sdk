// Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
// Parent entry for the Pyodide runtime: exposes the host API over the WS server, then spawns a child
// node (Live's own process.execPath) WITH --experimental-wasm-jspi that runs the user's Python as WASM.

import { type ActivationContext } from "@ableton-extensions/sdk";
import { spawn, type ChildProcess } from "node:child_process";
import { randomBytes } from "node:crypto";
import * as fs from "node:fs";
import * as path from "node:path";
import { startServer } from "./server.js";

let child: ChildProcess | null = null;

const firstExisting = (...candidates: string[]): string =>
  candidates.find((c) => fs.existsSync(c)) ?? candidates[candidates.length - 1];

export function activate(activation: ActivationContext): void {
  const api = (activation as unknown as {
    initializeExtensionHost(opts: { apiVersion: string }): Record<
      string, Record<string, (...args: unknown[]) => unknown>
    >;
  }).initializeExtensionHost({ apiVersion: "1.0.0" });

  // packaged .ablx: child.mjs + user_ext.py sit next to this file; dev: bridge-app/child.mjs + repo example
  const childPath = firstExisting(
    path.join(__dirname, "child.mjs"),
    path.join(__dirname, "..", "child.mjs"),
  );
  const userExt = process.env.ABLETON_EXT_USER || firstExisting(
    path.join(__dirname, "user_ext.py"),
    path.join(__dirname, "..", "..", "python", "examples", "rename.py"),
  );
  const token = randomBytes(16).toString("hex");

  // OS-assigned port (so two installed extensions never collide) + token (only our child may connect)
  startServer(api, activation.hostApiVersion, {
    port: 0,
    token,
    onReady: (port) => {
      console.log(`[pyodide] bridge on :${port}; spawning WASM child for ${userExt}`);
      child = spawn(process.execPath, ["--experimental-wasm-jspi", childPath], {
        stdio: "inherit",
        env: {
          ...process.env,
          ABLETON_EXT_BRIDGE: `ws://127.0.0.1:${port}`,
          ABLETON_EXT_TOKEN: token,
          ABLETON_EXT_USER: userExt,
        },
      });
      child.on("exit", (code) => console.log(`[pyodide] child exited (${code})`));
      child.on("error", (err) => console.error("[pyodide] spawn failed:", err));
    },
  });

  for (const sig of ["exit", "SIGINT", "SIGTERM", "SIGHUP"] as const) {
    process.on(sig, () => { try { child?.kill(); } catch { /* gone */ } });
  }
}
