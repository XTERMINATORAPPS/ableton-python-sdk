# The Bridge extension

A generic Live extension that exposes the SDK over a localhost WebSocket. The source
in `src/` is **drop‑in** — you scaffold a real extension project (for the correct
`manifest.json`, `build.ts`, and `.env` with `EXTENSION_HOST_PATH`), then replace its
`src/` with these files.

## One‑time setup (after Node ≥ 24.14.1 is installed)

1. Scaffold a project **in this folder** (answer **UI? → No**):
   ```powershell
   cd ableton-python-sdk\bridge
   npx file:D:\path\to\extensions-sdk\ableton-create-extension-<ver>.tgz
   ```
   When prompted for the Live path, pick your Beta build.
2. Replace the generated `src/extension.ts` with the three files already here
   (`extension.ts`, `server.ts`, `marshal.ts`). Keep the generated `manifest.json`,
   `build.ts`, `package.json`, `tsconfig.json`, `.env`.
3. Add the WebSocket dependency:
   ```powershell
   npm install ws
   npm install --save-dev @types/ws
   ```
   (esbuild may warn about `ws`'s optional native deps `bufferutil` / `utf-8-validate`
   — safe to ignore, or `npm install bufferutil utf-8-validate` to silence.)
4. Make sure `build.ts` bundles (the scaffold default does: `bundle: true`,
   `platform: "node"`). No other change needed — esbuild follows the imports.

## Run it (M1 — `M1‑0` socket‑binding check)

1. In Live: Preferences → **Extensions** → enable **Developer Mode**.
2. `npm start`.
   - **Expected:** terminal prints
     `[bridge] listening on ws://127.0.0.1:17890` and `[bridge] ready.`
   - **If binding a listening socket fails** (the `M1‑0` risk), you'll see an
     `EACCES`/`EPERM`/permission error here. That means we flip the architecture so the
     Bridge *dials out* to a server Python hosts. Tell me and I'll switch it.
3. Prove the round‑trip from another terminal: `python ..\python\smoke.py`
   (see `python/smoke.py`). Expected output: `Live Set tempo: 120 bpm`.

When that works, M1 + M2 are done and we move to codegen (M3).
