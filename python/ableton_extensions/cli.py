# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""`ableton-ext` CLI - run a Python extension file against the Bridge."""

from __future__ import annotations

import argparse
import importlib.util
import os
import subprocess
import sys
import time
from typing import Optional

from .framework import Extension


def _load_extension(path: str) -> Extension:
    spec = importlib.util.spec_from_file_location("_user_extension", path)
    if spec is None or spec.loader is None:
        raise SystemExit(f"Cannot load extension file: {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules["_user_extension"] = module
    spec.loader.exec_module(module)
    for value in vars(module).values():
        if isinstance(value, Extension):
            return value
    raise SystemExit(
        f"No Extension instance found in {path}.\n"
        f"  `ableton-ext run` is for files that define an Extension (app = Extension(...)).\n"
        f"  If this is a connect() script, run it directly:  python \"{path}\""
    )


def _run_once(path: str, bridge: Optional[str]) -> None:
    app = _load_extension(path)
    if bridge:
        app._url = bridge
    app.run()


def _watch(path: str, bridge: Optional[str]) -> None:
    """Re-run the extension as a subprocess whenever its file changes."""
    env = dict(os.environ)
    if bridge:
        env["ABLETON_EXT_BRIDGE"] = bridge
    cmd = [sys.executable, "-m", "ableton_extensions.cli", "run", path]

    def spawn():
        return subprocess.Popen(cmd, env=env)

    print(f"[ableton-ext] watching {path} - edit + save to reload. Ctrl+C to stop.")
    proc = spawn()
    last = _mtime(path)
    try:
        while True:
            time.sleep(0.5)
            m = _mtime(path)
            if m is not None and m != last:
                last = m
                print("[ableton-ext] change detected - reloading...")
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                proc = spawn()
    except KeyboardInterrupt:
        proc.terminate()


def _mtime(path: str) -> Optional[float]:
    try:
        return os.path.getmtime(path)
    except OSError:
        return None


def main(argv: Optional[list] = None) -> None:
    parser = argparse.ArgumentParser(prog="ableton-ext", description="Run Python Ableton Live extensions.")
    sub = parser.add_subparsers(dest="cmd")
    run_p = sub.add_parser("run", help="Run an extension file.")
    run_p.add_argument("file", help="Path to a .py file defining an Extension.")
    run_p.add_argument("--bridge", default=None, help="Bridge URL (default ws://127.0.0.1:17890).")
    run_p.add_argument("--watch", action="store_true", help="Reload when the file changes.")

    bridge_p = sub.add_parser("install-bridge", help="Write the Bridge .ablx to drag into Live (no Node needed).")
    bridge_p.add_argument("--to", default=".", help="Directory to write ableton-python-bridge.ablx into.")

    build_p = sub.add_parser("build", help="Package an extension into one universal .ablx (all OSes).")
    build_p.add_argument("file", help="Path to a .py file defining an Extension.")
    build_p.add_argument("-o", "--output", default=None, help="Output .ablx path.")
    build_p.add_argument("--name", default=None, help="Override the extension name.")
    build_p.add_argument("--author", default=None, help="Override the author.")
    build_p.add_argument("--version", default=None, help="Override the version.")

    args = parser.parse_args(argv)
    if args.cmd == "run":
        if args.watch:
            _watch(args.file, args.bridge)
        else:
            _run_once(args.file, args.bridge)
    elif args.cmd == "install-bridge":
        from ._bridge import install_bridge
        install_bridge(args.to)
    elif args.cmd == "build":
        from ._build import build
        build(args.file, output=args.output, name=args.name, author=args.author, version=args.version)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
