# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Extract the SDK API surface from `index.d.cts` into a JSON manifest.

The Python model is hand-authored (the API is small + fixed), but this tool gives a machine-checkable
contract: which RPC methods exist and which are callback-style. Used by the contract test to ensure the
Bridge's CALLBACK_METHODS and the Python model stay in sync with the SDK.

Usage:
    python codegen/extract_api.py [path/to/index.d.cts] [-o codegen/api_manifest.json]

Default input: the SDK package shipped next to this repo
(../extensions-sdk-*/ableton-extensions-sdk-*/package/dist/index.d.cts).
"""

from __future__ import annotations

import argparse
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)


def find_default_dts() -> str | None:
    # check a copy in codegen/, then the sibling SDK distribution
    local = os.path.join(HERE, "index.d.cts")
    if os.path.exists(local):
        return local
    for base in (os.path.dirname(REPO), REPO):
        hits = glob.glob(os.path.join(base, "extensions-sdk-*", "ableton-extensions-sdk-*", "package", "dist", "index.d.cts"))
        if hits:
            return hits[0]
    return None


def _interface_body(src: str, name: str) -> str:
    m = re.search(r"interface\s+" + re.escape(name) + r"\s*\{", src)
    if not m:
        return ""
    i = m.end()
    depth = 1
    while i < len(src) and depth:
        if src[i] == "{":
            depth += 1
        elif src[i] == "}":
            depth -= 1
        i += 1
    return src[m.end():i - 1]


def _strip_comments(s: str) -> str:
    s = re.sub(r"/\*.*?\*/", "", s, flags=re.S)
    s = re.sub(r"//[^\n]*", "", s)
    return s


def _split_members(body: str) -> list[str]:
    """Split an interface body into top-level members, on `;` at brace/paren depth 0.

    Object-literal arg types (`{ a: string; b: number }`) and callback param types nest
    semicolons; a naive split on `;` mangles them, so we track depth and only break outside.
    """
    members, depth, start = [], 0, 0
    for i, ch in enumerate(body):
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == ";" and depth == 0:
            members.append(body[start:i])
            start = i + 1
    tail = body[start:]
    if tail.strip():
        members.append(tail)
    return members


def parse_module_methods(src: str, interface: str, prefix: str) -> list[dict]:
    """Parse members of an internal module interface.

    Handles both declaration forms used by the SDK:
      - arrow property:  `name: (args) => ret`
      - method shorthand: `name(args): ret`
    A member is callback-style if `onResult`/`onError` appear anywhere in its signature.
    """
    body = _strip_comments(_interface_body(src, interface))
    out = []
    for member in _split_members(body):
        m = member.strip()
        nm = re.match(r"(\w+)\s*[:(]", m)
        if not nm:
            continue
        name = nm.group(1)
        is_callback = "onResult" in m or "onError" in m
        out.append({"method": f"{prefix}.{name}", "name": name, "callback": is_callback})
    return out


def parse_classes(src: str) -> list[dict]:
    classes = []
    for m in re.finditer(r"declare class (\w+)<", src):
        name = m.group(1)
        # className literal, if any, in the next ~400 chars
        tail = src[m.end():m.end() + 400]
        cn = re.search(r'className\s*=\s*"([^"]+)"', tail)
        classes.append({"name": name, "className": cn.group(1) if cn else None})
    return classes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("dts", nargs="?", default=None)
    ap.add_argument("-o", "--output", default=os.path.join(HERE, "api_manifest.json"))
    args = ap.parse_args()

    dts = args.dts or find_default_dts()
    if not dts or not os.path.exists(dts):
        sys.exit("Could not find index.d.cts. Pass its path explicitly.")
    src = open(dts, encoding="utf-8").read()

    methods = (
        parse_module_methods(src, "DataModelModule_1_0_0", "dataModel")
        + parse_module_methods(src, "ResourcesModule_1_0_0", "resources")
        + parse_module_methods(src, "UiModule_1_0_0", "ui")
        + parse_module_methods(src, "CommandsModule_1_0_0", "commands")
    )
    manifest = {
        "source": os.path.relpath(dts, REPO),
        "methods": methods,
        "callback_methods": sorted(x["method"] for x in methods if x["callback"]),
        "classes": parse_classes(src),
    }
    with open(args.output, "w", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2)
    print(f"wrote {args.output}: {len(methods)} methods "
          f"({len(manifest['callback_methods'])} callback), {len(manifest['classes'])} classes")


if __name__ == "__main__":
    main()
