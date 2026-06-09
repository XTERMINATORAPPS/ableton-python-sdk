# `_bridge/extension.js` is generated

This ships the **dev Bridge** JS inside the wheel so developers need only Python:
`ableton-ext install-bridge` zips this into `ableton-python-bridge.ablx` on demand (pure `zipfile`,
no Node).

It's bundled from `bridge/src/extension.ts` (+ `server.ts`, `marshal.ts`, `ws`) by esbuild — the same
maintainer step that builds `_embedded/extension.js`:

```powershell
cd bridge-app
Copy-Item ..\bridge\src\*.ts .\src\ -Force
npx tsx build-embedded.ts        # writes _embedded/extension.js AND _bridge/extension.js
```

Regenerate before `python -m build`.
