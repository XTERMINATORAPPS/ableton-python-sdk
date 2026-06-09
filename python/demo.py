# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""M3 demo - read the Set and write to it, all in Python.

Prereqs:
  - Live Beta open with the Bridge running (`npm start` in ../bridge-app, v0.0.2+).
  - pip install websocket-client
Run from this folder:
  cd python
  python demo.py
"""

from ableton_extensions import connect, NoteDescription, MidiTrack

app = connect()
song = app.song

print(f"Tempo: {song.tempo} bpm")
print(f"Scale: {song.scale_name}  root={song.root_note}  mode={'on' if song.scale_mode else 'off'}  "
      f"intervals={song.scale_intervals}")

print("Tracks:")
for tr in song.tracks:
    print(f"  - {tr.name}  ({type(tr).__name__}, {len(tr.devices)} device(s))")

# --- write: add a 4-note clip to the first MIDI track (arrangement, beat 0, length 4) ---
midi = next((t for t in song.tracks if isinstance(t, MidiTrack)), None)
if midi:
    clip = midi.create_midi_clip(0.0, 4.0)
    clip.name = "Made in Python"
    clip.notes = [
        NoteDescription(pitch=60 + i * 4, start_time=float(i), duration=0.9, velocity=100)
        for i in range(4)
    ]
    print(f"\nOK Created a 4-note MIDI clip '{clip.name}' on '{midi.name}'.")
    print("  Switch Live to ARRANGEMENT view (Tab) to see it at bar 1.")
else:
    print("\nNo MIDI track found - add one in Live, then rerun to test the write path.")

app.close()
