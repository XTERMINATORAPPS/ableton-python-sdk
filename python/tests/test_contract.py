# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Contract test: the Bridge's CALLBACK_METHODS must match the SDK manifest.

Run `python codegen/extract_api.py` first to produce codegen/api_manifest.json. If it's absent,
this test is skipped (so the suite passes without the SDK present, e.g. in a fresh checkout).
"""

import json
import os
import re

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))  # tests -> python -> repo
PKG_DIR = os.path.join(os.path.dirname(HERE), "ableton_extensions")
MANIFEST = os.path.join(REPO, "codegen", "api_manifest.json")
SERVER_TS = os.path.join(REPO, "bridge", "src", "server.ts")

# special-shaped host callbacks the Bridge handles explicitly (not in CALLBACK_METHODS)
SPECIAL = {"ui.showProgressDialog", "ui.registerContextMenuAction"}


@pytest.mark.skipif(not os.path.exists(MANIFEST), reason="run codegen/extract_api.py to generate the manifest")
def test_bridge_callback_set_matches_sdk():
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    expected = set(manifest["callback_methods"]) - SPECIAL

    src = open(SERVER_TS, encoding="utf-8").read()
    block = re.search(r"CALLBACK_METHODS = new Set<string>\(\[(.*?)\]\)", src, re.S)
    assert block, "could not find CALLBACK_METHODS in server.ts"
    found = set(re.findall(r'"([^"]+)"', block.group(1)))

    missing = expected - found
    extra = found - expected
    assert not missing, f"Bridge is missing callback methods from the SDK: {sorted(missing)}"
    assert not extra, f"Bridge lists callback methods not in the SDK: {sorted(extra)}"


def _all_source() -> str:
    """Every Python source file in the package + the Bridge server, concatenated."""
    parts = []
    for fn in os.listdir(PKG_DIR):
        if fn.endswith(".py"):
            parts.append(open(os.path.join(PKG_DIR, fn), encoding="utf-8").read())
    parts.append(open(SERVER_TS, encoding="utf-8").read())
    return "\n".join(parts)


@pytest.mark.skipif(not os.path.exists(MANIFEST), reason="run codegen/extract_api.py to generate the manifest")
def test_every_sdk_method_is_wrapped():
    """All 123 SDK methods must be referenced somewhere - Python calls "mod.name", and the Bridge
    invokes a few (registerCommand/registerContextMenuAction/showProgressDialog) as api.mod.name(...)."""
    manifest = json.load(open(MANIFEST, encoding="utf-8"))
    src = _all_source()
    missing = []
    for m in manifest["methods"]:
        method, name = m["method"], m["name"]
        # referenced either as the dotted RPC string (Python) or the bare member call (Bridge)
        if method not in src and f".{name}(" not in src and f".{name} " not in src:
            missing.append(method)
    assert not missing, f"SDK methods not wrapped/referenced anywhere: {sorted(missing)}"
