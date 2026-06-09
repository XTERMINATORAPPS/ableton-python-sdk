# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Example extension: right-click a MIDI clip -> "Humanize" (jitter velocity + timing).

Run it (from this folder, with the Bridge running in Live):
    python humanize.py
    # or:  ableton-ext run humanize.py   (after `pip install -e .`)

Then in Live: right-click a MIDI clip that has notes -> "Humanize".
"""

import random

from ableton_extensions import Extension

app = Extension("Humanizer", author="XTERMINATORAPPS", version="0.1.0")


@app.context_menu("MidiClip", "Humanize")
def humanize(clip):
    notes = clip.notes
    if not notes:
        print(f"'{clip.name}' has no notes.")
        return
    for n in notes:
        base_vel = n.velocity if n.velocity is not None else 100.0
        n.velocity = max(1.0, min(127.0, base_vel + random.uniform(-15, 15)))
        n.start_time = max(0.0, n.start_time + random.uniform(-0.03, 0.03))
    clip.notes = notes
    print(f"Humanized {len(notes)} notes in '{clip.name}'.")


@app.context_menu("MidiClip", "Quantize to Scale")
def quantize_to_scale(clip):
    """Snap every note's pitch to the nearest note in Live's current scale."""
    song = app.song
    root, intervals = song.root_note, song.scale_intervals
    allowed = {(root + iv) % 12 for iv in intervals} or set(range(12))

    def nearest(pitch: int) -> int:
        for d in range(0, 12):
            for cand in (pitch - d, pitch + d):
                if cand % 12 in allowed:
                    return cand
        return pitch

    notes = clip.notes
    for n in notes:
        n.pitch = nearest(n.pitch)
    clip.notes = notes
    print(f"Snapped {len(notes)} notes to {song.scale_name}.")


if __name__ == "__main__":
    app.run()
