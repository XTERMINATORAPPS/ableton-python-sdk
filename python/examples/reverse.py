# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Reverse the notes of a MIDI clip in time (mirror them within their own span).

Right-click a MIDI clip -> "Reverse notes".  Run:  ableton-ext run examples/reverse.py
"""

from ableton_extensions import Extension, MidiClip

app = Extension("Reverse", author="XTERMINATORAPPS", version="0.1.0")


@app.context_menu("MidiClip", "Reverse notes")
def reverse(clip: MidiClip):
    notes = clip.notes
    if not notes:
        print("Clip has no notes.")
        return
    lo = min(n.start_time for n in notes)
    hi = max(n.start_time + n.duration for n in notes)
    for n in notes:
        n.start_time = lo + hi - (n.start_time + n.duration)
    clip.notes = notes
    print(f"Reversed {len(notes)} notes")


if __name__ == "__main__":
    app.run()
