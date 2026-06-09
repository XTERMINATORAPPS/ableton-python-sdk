# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Quantize note starts to a 1/16 grid (0.25 beats), as one undo step.

Right-click a MIDI clip -> "Quantize 1/16".  Run:  ableton-ext run examples/quantize.py
"""

from ableton_extensions import Extension, MidiClip

app = Extension("Quantize", author="XTERMINATORAPPS", version="0.1.0")

GRID = 0.25  # 1/16 note in beats


@app.context_menu("MidiClip", "Quantize 1/16")
def quantize(clip: MidiClip):
    notes = clip.notes
    moved = 0
    for n in notes:
        snapped = round(n.start_time / GRID) * GRID
        if snapped != n.start_time:
            n.start_time = snapped
            moved += 1
    with app.transaction():
        clip.notes = notes
    print(f"Quantized {moved} of {len(notes)} notes")


if __name__ == "__main__":
    app.run()
