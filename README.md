# Ableton Extensions Python SDK

By [**XTERMINATORAPPS**](https://www.xterminatorapps.shop)

Write Ableton Live extensions in **Python**, on top of Ableton's official Extensions SDK.

Add right-click menu actions, read and write the Live Set (tracks, clips, notes, scenes, devices,
parameters, racks, take lanes, cue points), show modal dialogs and progress bars -- all from Python.
When you are done, build a single `.ablx` that installs on Windows and macOS with no Python on the
user's machine.

> Beta. Free and MIT-licensed. Not affiliated with or endorsed by Ableton AG.

## Quick start

```
pip install ableton-extensions
```

Write an extension (`my_ext.py`):

```python
from ableton_extensions import Extension, MidiClip

app = Extension("My Tool")

@app.context_menu("MidiClip", "Humanize")
def humanize(clip: MidiClip):
    notes = clip.notes
    for n in notes:
        n.velocity = max(1, min(127, (n.velocity or 100) + 5))
    clip.notes = notes

if __name__ == "__main__":
    app.run()
```

Test it live (fast loop, uses your Python):

```
ableton-ext install-bridge     # writes a small bridge .ablx -- drag it into Live once
ableton-ext run my_ext.py      # right-click a MIDI clip in Live -> "Humanize"
```

Ship it (one universal file, no Python needed by the user):

```
ableton-ext build my_ext.py    # -> My-Tool-0.1.0.ablx (~6 MB)
```

Your user drags that `.ablx` into Live -> Settings -> Extensions. Done. No Python, no Node, no
Developer Mode, no native binary (so no Gatekeeper / SmartScreen warning). The same file runs on
Windows, Intel Mac, and Apple Silicon, because the Python runs as WebAssembly (Pyodide) inside Live.

## How it works

Live's Extension Host runs JavaScript, not Python. This SDK bridges that gap:

- **Dev loop:** a small bridge extension opens a localhost WebSocket mirroring the host API; your
  Python (run with `ableton-ext run`) connects to it and drives Live.
- **Packaged `.ablx`:** the same host API is exposed to a bundled WebAssembly Python runtime, so the
  whole thing is one cross-platform file with nothing native to install.

The wire protocol shared by both sides is documented in [PROTOCOL.md](PROTOCOL.md).

## Repository layout

```
docs/                 static documentation site
bridge/               TypeScript bridge sources (server, marshalling, entry points)
bridge-app/           build harness for the bridge / WASM bundle (maintainer use)
codegen/              extracts the SDK API surface into a manifest (drives the contract test)
python/
  ableton_extensions/ the pip package (object model, framework, CLI, build)
  examples/           ready-to-run example extensions
  tests/              offline unit + contract tests
```

The Pyodide runtime under `python/ableton_extensions/_pyodide/` and the bridge bundle under
`_bridge/` are **generated** (see their README files) and ship inside the published wheel.

## Limits

This SDK can only do what Ableton's official Extensions SDK exposes. It is request/response only:
no observers, no transport/playback, no automation, and device parameter values are raw internal
numbers. See the "Honest limits" page in the docs.

## License

MIT. See [LICENSE](LICENSE). An independent, unofficial integration with Ableton Live's Extensions
SDK; not affiliated with Ableton AG.

---

Made by **XTERMINATORAPPS**. More tools and plugins at **https://www.xterminatorapps.shop**
