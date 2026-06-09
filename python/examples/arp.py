# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Arpeggiate: turn the chord in a clip into a 1/16 up-pattern across the clip's span.

Right-click a MIDI clip -> "Arpeggiate (up)".  Run:  ableton-ext run examples/arp.py
"""

from ableton_extensions import Extension, MidiClip, NoteDescription

app = Extension("Arp", author="XTERMINATORAPPS", version="0.1.0")

STEP = 0.25  # 1/16 note in beats


@app.context_menu("MidiClip", "Arpeggiate (up)")
def arpeggiate(clip: MidiClip):
    notes = clip.notes
    if not notes:
        print("Clip has no notes.")
        return
    pitches = sorted({n.pitch for n in notes})
    lo = min(n.start_time for n in notes)
    hi = max(n.start_time + n.duration for n in notes)
    vel = sum(n.velocity or 100 for n in notes) / len(notes)

    out = []
    t, i = lo, 0
    while t < hi - 1e-9:
        out.append(NoteDescription(pitch=pitches[i % len(pitches)], start_time=t, duration=STEP, velocity=vel))
        t += STEP
        i += 1
    clip.notes = out
    print(f"Arpeggiated {len(pitches)} pitches into {len(out)} steps")


if __name__ == "__main__":
    app.run()
