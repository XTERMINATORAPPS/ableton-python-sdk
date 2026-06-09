# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Give a clip a random color. Works on MIDI and audio clips.

Right-click a clip -> "Random color".  Run:  ableton-ext run examples/colorize.py
"""

import random

from ableton_extensions import Extension

app = Extension("Colorize", author="XTERMINATORAPPS", version="0.1.0")


def _recolor(clip):
    clip.color = random.randint(0, 0xFFFFFF)
    print(f"Recolored '{clip.name}' -> {clip.color:#08x}")


@app.context_menu("MidiClip", "Random color")
def color_midi(clip):
    _recolor(clip)


@app.context_menu("AudioClip", "Random color")
def color_audio(clip):
    _recolor(clip)


if __name__ == "__main__":
    app.run()
