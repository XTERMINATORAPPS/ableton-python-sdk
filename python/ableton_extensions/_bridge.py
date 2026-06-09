# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""`ableton-ext install-bridge` - hand the developer a ready-to-install Bridge .ablx.

The Bridge's bundled JS ships inside this package (`_bridge/extension.js`), so we can assemble the
`.ablx` in pure Python with zipfile - no Node, no separate download. Developers only need Python.
"""

from __future__ import annotations

import json
import os
import zipfile

BRIDGE_JS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_bridge", "extension.js")
ABLX_NAME = "ableton-python-bridge.ablx"

MANIFEST = {
    "name": "ableton-python-bridge",
    "author": "XTERMINATORAPPS",
    "entry": "extension.js",
    "version": "1.0.0",
    "minimumApiVersion": "1.0.0",
}


def export_bridge(target_dir: str = ".") -> str:
    """Write ableton-python-bridge.ablx into target_dir; return its path."""
    if not os.path.exists(BRIDGE_JS):
        raise SystemExit(
            "The bundled Bridge is missing (_bridge/extension.js).\n"
            "If you're building from source, generate it once with:\n"
            "  cd bridge-app && npx tsx build-embedded.ts"
        )
    os.makedirs(target_dir, exist_ok=True)
    out = os.path.join(os.path.abspath(target_dir), ABLX_NAME)
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        z.writestr("manifest.json", json.dumps(MANIFEST, indent=2))
        z.write(BRIDGE_JS, "extension.js")
    return out


def install_bridge(target_dir: str = ".") -> None:
    out = export_bridge(target_dir)
    print(f"[bridge] wrote {out}")
    print("Next: open Ableton Live -> Settings -> Extensions and drag this .ablx onto the window")
    print("(or use 'Choose file'). It installs without Developer Mode. Then: ableton-ext run my_ext.py")
