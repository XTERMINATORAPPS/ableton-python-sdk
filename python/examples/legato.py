# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Legato: stretch each note so it ends where the next one begins. No gaps.

Right-click a MIDI clip -> "Legato".  Run:  ableton-ext run examples/legato.py
"""

from ableton_extensions import Extension, MidiClip

app = Extension("Legato", author="XTERMINATORAPPS", version="0.1.0")


@app.context_menu("MidiClip", "Legato")
def legato(clip: MidiClip):
    notes = clip.notes
    starts = sorted({n.start_time for n in notes})
    changed = 0
    for n in notes:
        later = [s for s in starts if s > n.start_time]
        if later:
            n.duration = later[0] - n.start_time
            changed += 1
    clip.notes = notes
    print(f"Connected {changed} notes")


if __name__ == "__main__":
    app.run()
