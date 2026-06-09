# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""`ableton-ext build` - package a Python extension into one universal `.ablx`.

The `.ablx` carries a WebAssembly Python runtime (Pyodide), so a single file installs and runs on
Windows and macOS (Intel + Apple Silicon) alike - no native binary, no per-OS build. On activation
the bundled JS spawns Live's own node with the JSPI flag and runs the extension's Python as WASM.
"""

from __future__ import annotations

import json
import os
import re
import sys
import zipfile
from typing import Optional

HERE = os.path.dirname(os.path.abspath(__file__))
PYODIDE_DIR = os.path.join(HERE, "_pyodide")
RUNTIME_PY = ["__init__.py", "_transport.py", "types.py", "model.py", "transaction.py", "framework.py"]


def _slug(name: str) -> str:
    return re.sub(r"\s+", "-", name.strip()) or "extension"


def _load_metadata(user_file: str) -> dict:
    """Import the user's file and read the Extension's name/author/version."""
    import importlib.util

    from .framework import Extension

    spec = importlib.util.spec_from_file_location("_user_extension_meta", user_file)
    if spec is None or spec.loader is None:
        raise SystemExit(f"Cannot load extension file: {user_file}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["_user_extension_meta"] = module
    spec.loader.exec_module(module)
    for value in vars(module).values():
        if isinstance(value, Extension):
            return {"name": value.name, "author": value.author, "version": value.version}
    raise SystemExit(f"No Extension instance found in {user_file}.")


def _check_runtime() -> None:
    needed = [os.path.join(PYODIDE_DIR, "extension.js"),
              os.path.join(PYODIDE_DIR, "child.mjs"),
              os.path.join(PYODIDE_DIR, "pyodide", "pyodide.asm.wasm")]
    if not all(os.path.exists(p) for p in needed):
        raise SystemExit(
            "The WASM runtime is missing from this install (_pyodide/).\n"
            "If you're building from source, generate it once with:\n"
            "  cd bridge-app && npx tsx build-pyodide-pkg.ts"
        )


def build(user_file: str, output: Optional[str] = None, name: Optional[str] = None,
          author: Optional[str] = None, version: Optional[str] = None) -> str:
    if not os.path.exists(user_file):
        raise SystemExit(f"No such file: {user_file}")
    _check_runtime()

    meta = _load_metadata(user_file)
    name = name or meta["name"]
    author = author or meta["author"]
    version = version or meta["version"]
    manifest = {"name": name, "author": author, "entry": "extension.js",
                "version": version, "minimumApiVersion": "1.0.0"}
    out_path = output or f"{_slug(name)}-{version}.ablx"

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("manifest.json", json.dumps(manifest, indent=2))
        z.write(os.path.join(PYODIDE_DIR, "extension.js"), "extension.js")
        z.write(os.path.join(PYODIDE_DIR, "child.mjs"), "child.mjs")
        # the WASM runtime
        pyo = os.path.join(PYODIDE_DIR, "pyodide")
        for f in os.listdir(pyo):
            z.write(os.path.join(pyo, f), f"pyodide/{f}")
        # the SDK's Python + the user's extension
        for f in RUNTIME_PY:
            z.write(os.path.join(HERE, f), f"ableton_extensions/{f}")
        z.write(os.path.abspath(user_file), "user_ext.py")
        # sibling assets (e.g. modal .html) so the extension can load them at runtime
        user_dir = os.path.dirname(os.path.abspath(user_file))
        for f in sorted(os.listdir(user_dir)):
            if f.lower().endswith((".html", ".css")):
                z.write(os.path.join(user_dir, f), f"assets/{f}")

    size_mb = os.path.getsize(out_path) / (1024 * 1024)
    print(f"[build] wrote {out_path} ({size_mb:.1f} MB) - one file, installs on Windows and macOS.")
    print("[build] drag it into Live -> Settings -> Extensions (no Developer Mode, no Python needed).")
    return out_path
