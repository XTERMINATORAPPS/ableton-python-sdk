# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""P1 coverage test - exercise every model wrapper against Live and report what works.

Unlike test_all.py (a quick smoke that aborts on first failure), this runs EVERY check independently
and prints PASS / FAIL / SKIP for each, so one broken wrapper doesn't hide the rest. It is
self-contained (generates its own WAV for the audio/Simpler paths) and self-cleaning (everything it
creates is deleted at the end).

Run with the Bridge up (npm start) + Live open:
    python test_coverage.py
"""

import math
import os
import struct
import tempfile
import traceback
import wave

from ableton_extensions import (
    AbletonError, AudioTrack, DeletedObjectError, MidiClip, WrongTypeError, connect,
)

PASS, FAIL, SKIP = "[PASS]", "[FAIL]", "[SKIP]"
results = []


def check(name, fn):
    """Run fn(); record PASS, or SKIP (via Skip), or FAIL with the error."""
    try:
        detail = fn()
        results.append((PASS, name, detail or ""))
        print(f"  {PASS} {name}  {detail or ''}")
    except Skip as s:
        results.append((SKIP, name, str(s)))
        print(f"  {SKIP} {name}  {s}")
    except Exception as e:  # noqa: BLE001
        results.append((FAIL, name, f"{type(e).__name__}: {e}"))
        print(f"  {FAIL} {name}  -> {type(e).__name__}: {e}")


class Skip(Exception):
    pass


def make_wav():
    path = os.path.join(tempfile.gettempdir(), "__cov_test__.wav")
    with wave.open(path, "w") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(44100)
        w.writeframes(b"".join(
            struct.pack("<h", int(0.2 * 32767 * math.sin(2 * math.pi * 440 * i / 44100)))
            for i in range(22050)  # 0.5s 440 Hz tone
        ))
    return path


def main():
    app = connect()
    song = app.song
    created_tracks = []
    created_scenes = []
    created_cues = []
    wav = make_wav()

    try:
        midi = song.create_midi_track()
        created_tracks.append(midi)
        midi.name = "__cov_test__"

        # ---- Clip properties ----
        print("\n== Clip properties ==")
        clip = midi.create_midi_clip(0.0, 4.0)

        def name_rt():
            clip.name = "covclip"
            assert clip.name == "covclip", clip.name
            return "name round-trip"
        check("clip.name set/get", name_rt)

        def looping_rt():
            clip.looping = False
            a = clip.looping
            clip.looping = True
            return f"False->{a}->True->{clip.looping}"
        check("clip.looping set/get", looping_rt)

        def color_rt():
            clip.color = 0xFF8800
            return f"color={clip.color:#08x}"
        check("clip.color set/get", color_rt)

        def muted_rt():
            clip.muted = True
            a = clip.muted
            clip.muted = False
            return f"True->{a}->False->{clip.muted}"
        check("clip.muted set/get", muted_rt)

        check("clip read-only props", lambda: (
            f"start={clip.start_time} end={clip.end_time} dur={clip.duration} "
            f"loop[{clip.loop_start},{clip.loop_end}] marker[{clip.start_marker},{clip.end_marker}]"))

        def clip_parent():
            from ableton_extensions import Track
            p = clip.parent
            assert isinstance(p, Track), type(p).__name__
            return f"clip.parent -> {type(p).__name__} '{p.name}'"
        check("clip.parent (getObjectCanonicalParent)", clip_parent)

        # ---- Session view: clip slots ----
        print("\n== Session view ==")
        def slot_cycle():
            slots = midi.clip_slots
            if not slots:
                raise Skip("track has no clip slots")
            slot = slots[0]
            c = slot.create_midi_clip(4.0)
            got = slot.clip
            assert isinstance(got, MidiClip), type(got).__name__
            slot.delete_clip()
            return f"{len(slots)} slots; created+resolved+deleted a session clip"
        check("clipslot create/resolve/delete", slot_cycle)

        # ---- Scenes ----
        def scene_cycle():
            n0 = len(song.scenes)
            sc = song.create_scene(n0)  # append
            created_scenes.append(sc)
            sc.name = "covscene"
            assert sc.name == "covscene", sc.name
            dup = song.duplicate_scene(sc)
            created_scenes.append(dup)
            return f"{n0}->{len(song.scenes)} scenes; name + duplicate ok"
        check("scene create/name/duplicate", scene_cycle)

        # ---- Take lanes ----
        print("\n== Take lanes ==")
        def takelane_cycle():
            tl = midi.create_take_lane()
            tl.name = "covtake"
            tc = tl.create_midi_clip(0.0, 2.0)
            assert isinstance(tc, MidiClip)
            return f"take lane '{tl.name}' with {len(tl.clips)} clip(s)"
        check("take lane create/name/clip", takelane_cycle)

        # ---- Audio path ----
        print("\n== Audio (import / create / warp / render) ==")
        audio = song.create_audio_track()
        created_tracks.append(audio)
        audio.name = "__cov_audio__"
        imported = {"path": None}

        def do_import():
            imported["path"] = app.resources.import_into_project(wav)
            return f"imported -> {imported['path']}"
        check("resources.import_into_project", do_import)

        aclip = {"c": None}

        def do_create_audio():
            if not imported["path"]:
                raise Skip("import failed; no path to create from")
            aclip["c"] = audio.create_audio_clip(imported["path"], 0.0, None)
            return f"audio clip at bar 1, file={aclip['c'].file_path}"
        check("AudioTrack.create_audio_clip", do_create_audio)

        def warp_props():
            c = aclip["c"]
            if c is None:
                raise Skip("no audio clip")
            c.warping = True
            wm = c.warp_mode
            markers = c.warp_markers
            return f"warping={c.warping} mode={wm.name} markers={len(markers)}"
        check("audio clip warp props", warp_props)

        def do_render():
            out = app.resources.render_pre_fx_audio(audio, 0.0, 1.0)
            ok = bool(out) and os.path.exists(out)
            return f"rendered -> {out} (exists={ok})"
        check("resources.render_pre_fx_audio", do_render)

        def takelane_audio():
            if not imported["path"]:
                raise Skip("no imported audio path")
            tl = audio.create_take_lane()
            tl.create_audio_clip(imported["path"], 0.0)
            return f"take-lane audio clip; {len(tl.clips)} clip(s)"
        check("TakeLane.create_audio_clip", takelane_audio)

        # ---- Simpler ----
        print("\n== Simpler ==")
        def simpler_cycle():
            dev = midi.insert_device("Simpler", 0)
            from ableton_extensions import Simpler
            if not isinstance(dev, Simpler):
                raise Skip(f"inserted device resolved as {type(dev).__name__}, not Simpler")
            s = dev.replace_sample(wav)
            return f"Simpler sample -> {dev.sample.file_path if dev.sample else None}"
        check("Simpler insert + replace_sample", simpler_cycle)

        # ---- Racks / chains ---- (use the audio track: no instrument-ordering constraints)
        print("\n== Racks / chains ==")
        def rack_cycle():
            from ableton_extensions import RackDevice
            dev = audio.insert_device("Audio Effect Rack", 0)
            if not isinstance(dev, RackDevice):
                raise Skip(f"inserted device resolved as {type(dev).__name__}, not RackDevice")
            ch = dev.insert_chain(0)
            ch.insert_device("Reverb", 0)
            mix = ch.mixer
            _ = mix.volume.value
            return f"rack: {len(dev.chains)} chain(s), chain has {len(ch.devices)} device(s), mixer ok"
        check("rack insert_chain + chain insert_device + mixer", rack_cycle)

        # ---- Cue points ----
        print("\n== Cue points ==")
        def cue_cycle():
            cp = song.create_cue_point(8.0)
            created_cues.append(cp)
            cp.name = "covcue"
            return f"cue '{cp.name}' @ {cp.time}"
        check("cue point create/name", cue_cycle)

        # ---- Track ops + device params ----
        print("\n== Track ops + device params ==")
        def duplicate_track():
            dup = song.duplicate_track(midi)
            created_tracks.append(dup)
            return f"duplicated track -> {dup.name}"
        check("song.duplicate_track", duplicate_track)

        def param_detail():
            ptrk = song.create_midi_track()  # fresh track: no instrument before the audio effect
            created_tracks.append(ptrk)
            rev = ptrk.insert_device("Reverb", 0)
            params = rev.parameters
            p = params[0]
            quantized = [q for q in params if q.is_quantized]
            items = quantized[0].value_items if quantized else []
            return (f"{len(params)} params; '{p.name}' min={p.min} max={p.max} "
                    f"default={p.default_value}; {len(quantized)} quantized; "
                    f"first-quantized items={len(items)}")
        check("device params (min/max/quantized/value_items)", param_detail)

        # ---- Commands (executeCommand round-trip) ----
        print("\n== Commands ==")
        def execute_command_rt():
            import threading
            fired = threading.Event()
            got = {}

            def handler(cid, args):
                if cid == "covcmd":
                    got["args"] = args
                    fired.set()

            app.transport.set_event_handler(handler)
            app.transport.call("bridge.registerCommand", "covcmd")
            app.execute_command("covcmd", "hello", 42)
            if not fired.wait(5):
                raise AssertionError("command did not fire within 5s")
            return f"registerCommand + executeCommand round-trip; args={got.get('args')}"
        check("commands.executeCommand round-trip", execute_command_rt)

        # ---- Typed errors (discover the real host messages) ----
        print("\n== Typed errors ==")
        def deleted_obj():
            victim = midi.create_midi_clip(16.0, 2.0)
            midi.delete_clip(victim)
            try:
                _ = victim.name  # using a deleted handle
            except AbletonError as e:
                cls = type(e).__name__
                expected = isinstance(e, DeletedObjectError)
                return f"raised {cls} (DeletedObjectError={expected}): {e}"
            raise AssertionError("no error raised for deleted-object access")
        check("deleted object -> error", deleted_obj)

        def wrong_type():
            # treat a track handle as a MIDI clip
            try:
                _ = MidiClip(app.transport, midi._h).notes
            except AbletonError as e:
                cls = type(e).__name__
                expected = isinstance(e, WrongTypeError)
                return f"raised {cls} (WrongTypeError={expected}): {e}"
            raise AssertionError("no error raised for wrong-type call")
        check("wrong-type handle -> error", wrong_type)

    finally:
        print("\n== Cleanup ==")
        for cp in created_cues:
            try:
                song.delete_cue_point(cp)
            except Exception:  # noqa: BLE001
                pass
        for sc in created_scenes:
            try:
                song.delete_scene(sc)
            except Exception:  # noqa: BLE001
                pass
        for tr in created_tracks:
            try:
                song.delete_track(tr)
            except Exception:  # noqa: BLE001
                pass
        try:
            os.remove(wav)
        except OSError:
            pass
        app.close()

    p = sum(1 for r in results if r[0] == PASS)
    f = sum(1 for r in results if r[0] == FAIL)
    s = sum(1 for r in results if r[0] == SKIP)
    print(f"\n================  {p} passed, {f} failed, {s} skipped  ================")
    if f:
        print("FAILURES:")
        for status, name, detail in results:
            if status == FAIL:
                print(f"  - {name}: {detail}")


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
