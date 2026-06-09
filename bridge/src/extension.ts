// Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
// Bridge entry point. Exposes the raw host module set over the WebSocket.

import { type ActivationContext } from "@ableton-extensions/sdk";
import { startServer, PORT } from "./server.js";

export function activate(activation: ActivationContext): void {
  // initializeExtensionHost is @internal but present at runtime: { commands, dataModel, environment, resources, ui }.
  const api = (activation as unknown as {
    initializeExtensionHost(opts: { apiVersion: string }): Record<
      string,
      Record<string, (...args: unknown[]) => unknown>
    >;
  }).initializeExtensionHost({ apiVersion: "1.0.0" });

  console.log(`[bridge] activating - host API ${activation.hostApiVersion}`);
  startServer(api, activation.hostApiVersion);
  console.log(`[bridge] ready. Connect a client to ws://127.0.0.1:${PORT}`);
}
