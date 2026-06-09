# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Turn each note in a MIDI clip into an in-key triad (root + 3rd + 5th) using the Set's scale.

Right-click a MIDI clip -> "Chordify (scale)".  Run:  ableton-ext run examples/chordify.py
"""

from dataclasses import replace

from ableton_extensions import Extension, MidiClip

app = Extension("Chordify", author="XTERMINATORAPPS", version="0.1.0")


def scale_pitches(root, intervals):
    pcs = {(root + iv) % 12 for iv in intervals}
    return [p for p in range(128) if p % 12 in pcs]


@app.context_menu("MidiClip", "Chordify (scale)")
def chordify(clip: MidiClip):
    scale = scale_pitches(app.song.root_note, app.song.scale_intervals)
    notes = clip.notes
    out = list(notes)
    for n in notes:
        # snap the root to the nearest scale pitch, then stack two scale steps up for 3rd and 5th
        idx = min(range(len(scale)), key=lambda i: abs(scale[i] - n.pitch))
        for step in (2, 4):
            if idx + step < len(scale):
                out.append(replace(n, pitch=scale[idx + step]))
    clip.notes = out
    print(f"Chordified {len(notes)} notes -> {len(out)} notes in {app.song.scale_name}")


if __name__ == "__main__":
    app.run()
