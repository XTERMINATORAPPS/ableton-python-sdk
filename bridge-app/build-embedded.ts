// Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
// Maintainer step: bundle the two JS entries shipped as Python package data.
//   embedded.ts  -> _embedded/extension.js  (baked into `ableton-ext build` output)
//   extension.ts -> _bridge/extension.js    (zipped by `ableton-ext install-bridge`)
// Run after copying bridge/src/*.ts into src/:  npx tsx build-embedded.ts
import * as esbuild from "esbuild";
import * as fs from "node:fs";

const common = {
  bundle: true,
  format: "cjs" as const,
  platform: "node" as const,
  sourcesContent: false,
  logLevel: "info" as const,
  minify: true,
};

const targets = [
  { entry: "src/embedded.ts", out: "../python/ableton_extensions/_embedded/extension.js" },
  { entry: "src/extension.ts", out: "../python/ableton_extensions/_bridge/extension.js" },
];

for (const t of targets) {
  fs.mkdirSync(t.out.slice(0, t.out.lastIndexOf("/")), { recursive: true });
  await esbuild.build({ ...common, entryPoints: [t.entry], outfile: t.out });
  console.log(`wrote ${t.out}`);
}
