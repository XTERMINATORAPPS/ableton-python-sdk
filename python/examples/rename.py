# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Rename a clip through a dialog. Works on MIDI and audio clips.

No HTML or JavaScript -- app.ui.prompt() builds the dialog for you.

Right-click a clip -> "Rename...".  Run:  ableton-ext run examples/rename.py
"""

from ableton_extensions import Extension

app = Extension("Rename", author="XTERMINATORAPPS", version="0.1.0")


def _rename(clip):
    name = app.ui.prompt("Clip name", default=clip.name)
    if name:
        clip.name = name
        print(f"Renamed to '{name}'")
    else:
        print("Rename cancelled")


@app.context_menu("MidiClip", "Rename...")
def rename_midi(clip):
    _rename(clip)


@app.context_menu("AudioClip", "Rename...")
def rename_audio(clip):
    _rename(clip)


if __name__ == "__main__":
    app.run()
