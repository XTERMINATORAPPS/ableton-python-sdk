// Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
// Maintainer step: assemble the Pyodide bundle shipped inside the pip wheel as package data.
//   _pyodide/extension.js   parent entry (esbuild, ws inlined)
//   _pyodide/child.mjs       child (copied; dependency-free)
//   _pyodide/pyodide/*       trimmed Pyodide runtime (~13 MB) loadable offline
// Run from bridge-app (needs pyodide + esbuild installed):  npx tsx build-pyodide-pkg.ts
import * as esbuild from "esbuild";
import * as fs from "node:fs";
import * as path from "node:path";

const OUT = path.resolve("../python/ableton_extensions/_pyodide");
const PYO_OUT = path.join(OUT, "pyodide");
fs.mkdirSync(PYO_OUT, { recursive: true });

// 1) parent entry
await esbuild.build({
  entryPoints: ["src/extension-pyodide.ts"],
  outfile: path.join(OUT, "extension.js"),
  bundle: true, format: "cjs", platform: "node", sourcesContent: false, logLevel: "info", minify: true,
});

// 2) child (no bundling needed; it's dependency-free)
fs.copyFileSync("child.mjs", path.join(OUT, "child.mjs"));

// 3) trimmed Pyodide runtime (drop UMD + source maps)
const PYO_SRC = path.resolve("node_modules/pyodide");
const files = ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"];
let total = 0;
for (const f of files) {
  const src = path.join(PYO_SRC, f);
  fs.copyFileSync(src, path.join(PYO_OUT, f));
  total += fs.statSync(src).size;
}
console.log(`wrote ${OUT}`);
console.log(`pyodide runtime: ${(total / 1024 / 1024).toFixed(1)} MB (${files.length} files)`);
