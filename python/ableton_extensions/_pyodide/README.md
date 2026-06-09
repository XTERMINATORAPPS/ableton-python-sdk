# `_pyodide/` is generated

`ableton-ext build` zips these into every universal `.ablx`. They are **not committed** (the WASM
runtime is ~13 MB) -- they're generated from source and ship in the published wheel.

Generate once (needs Node + `pyodide` installed in `bridge-app`):

```
cd bridge-app
npm install pyodide
Copy-Item ..\bridge\src\*.ts .\src\ -Force
npx tsx build-pyodide-pkg.ts
```

That produces:
- `extension.js` -- parent entry (starts the bridge, spawns the JSPI child)
- `child.mjs` -- loads Pyodide and runs the user's extension as WASM
- `pyodide/` -- the trimmed Pyodide runtime (pyodide.asm.wasm, python_stdlib.zip, ...)

Regenerate before `python -m build`.
