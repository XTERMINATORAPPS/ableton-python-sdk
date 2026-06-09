# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""End-to-end test of the Python SDK against a running Bridge.

Run (from this folder, with Live open + Bridge running via `npm start`):
    python test_all.py

It creates a temporary MIDI track named "__sdk_test__", exercises everything, then deletes it.
Each line is [PASS]/[FAIL]. A hung RPC fails via the 30s call timeout rather than blocking forever.
Watch the BRIDGE terminal too - with DEBUG on it logs each `-> method` and `<- ok/ERROR`.
"""

from __future__ import annotations

from ableton_extensions import (
    AbletonError,
    MidiClip,
    MidiTrack,
    NoteDescription,
    connect,
)
from ableton_extensions.framework import Environment, Resources

_results = {"pass": 0, "fail": 0}


def step(name, fn):
    try:
        info = fn() or ""
        print(f"  [PASS] {name}  {info}")
        _results["pass"] += 1
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"  [FAIL] {name}  -> {type(exc).__name__}: {exc}")
        _results["fail"] += 1
        return False


def main():
    app = connect()
    song = app.song
    t = app.transport
    print(f"Connected. Bridge welcome: {t.welcome}\n")

    state = {}

    print("== Reads ==")
    step("read tempo", lambda: _assert(isinstance(song.tempo, (int, float)) and song.tempo > 0, f"{song.tempo} bpm"))
    step("read grid_quantization", lambda: str(song.grid_quantization))
    step("read scale (root/name/intervals)", lambda: f"{song.scale_name} root={song.root_note} ints={song.scale_intervals}")
    step("read tracks + subclass resolution",
         lambda: _assert(all(type(x).__name__ in ("Track", "MidiTrack", "AudioTrack") for x in song.tracks),
                         f"{len(song.tracks)} tracks: {[type(x).__name__ for x in song.tracks]}"))

    print("\n== Writes (sync setters) ==")
    def tempo_roundtrip():
        orig = song.tempo
        song.tempo = 123.0
        ok = abs(song.tempo - 123.0) < 0.01
        song.tempo = orig
        return _assert(ok, "set->123->read->restore")
    step("tempo set/get round-trip", tempo_roundtrip)

    print("\n== Writes (callback methods: create) ==")
    def make_track():
        tr = song.create_midi_track()
        assert isinstance(tr, MidiTrack), f"got {type(tr).__name__}"
        tr.name = "__sdk_test__"
        state["track"] = tr
        return _assert(tr.name == "__sdk_test__", "created + named '__sdk_test__'")
    if not step("create_midi_track + set name", make_track):
        print("\nCannot continue without a test track. Aborting.")
        _summary(); app.close(); return

    track = state["track"]

    def make_clip():
        clip = track.create_midi_clip(0.0, 4.0)
        assert isinstance(clip, MidiClip)
        state["clip"] = clip
        return "clip at bar 1, length 4"
    step("create_midi_clip", make_clip)

    def notes_roundtrip():
        clip = state["clip"]
        clip.notes = [NoteDescription(pitch=60 + i, start_time=float(i), duration=0.5, velocity=90 + i) for i in range(4)]
        back = clip.notes
        return _assert(len(back) == 4 and sorted(n.pitch for n in back) == [60, 61, 62, 63], f"{len(back)} notes back")
    step("set/get notes (bigint-free dataclasses)", notes_roundtrip)

    print("\n== Transaction (batch -> one undo step) ==")
    def txn():
        before = len(track.arrangement_clips)
        with app.transaction():
            for i in range(3):
                track.create_midi_clip(8.0 + i * 4, 4.0)   # buffered, flushed on exit
        after = len(track.arrangement_clips)
        return _assert(after - before == 3, f"{before} -> {after} arrangement clips")
    step("create 3 clips in one transaction", txn)

    print("\n== Devices + parameters ==")
    def insert_dev():
        dev = track.insert_device("Reverb", 0)
        assert dev is not None
        state["dev"] = dev
        return f"inserted '{dev.name}'"
    have_dev = step("insert built-in device 'Reverb'", insert_dev)
    if have_dev:
        def read_params():
            params = state["dev"].parameters
            assert len(params) > 0
            state["params"] = params
            return f"{len(params)} parameters; first='{params[0].name}'"
        step("read device parameters", read_params)
        if "params" in state and state["params"]:
            p = state["params"][0]
            step("get_value (callback)", lambda: _assert(isinstance(p.get_value(), (int, float)), f"{p.name}={p.get_value()}"))
            def set_val():
                target = p.min + (p.max - p.min) * 0.5
                p.set_value(target)
                return f"set {p.name} -> ~{round(p.get_value(), 4)}"
            step("set_value (callback)", set_val)

    print("\n== Environment ==")
    env = Environment(t)
    step("environment.storage_directory", lambda: f"{env.storage_directory}")
    step("environment.temp_directory", lambda: f"{env.temp_directory}")
    step("environment.language", lambda: f"{env.language}")

    print("\n== Cleanup ==")
    def cleanup():
        before = len(song.tracks)
        song.delete_track(track)
        after = len(song.tracks)
        return _assert(after == before - 1, f"deleted test track ({before} -> {after})")
    step("delete_track", cleanup)

    _summary()
    app.close()


def _assert(cond, info=""):
    if not cond:
        raise AssertionError(info or "assertion failed")
    return info


def _summary():
    total = _results["pass"] + _results["fail"]
    print(f"\n================  {_results['pass']}/{total} passed, {_results['fail']} failed  ================")


if __name__ == "__main__":
    main()
