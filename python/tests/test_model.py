# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
from ableton_extensions.model import (
    AudioTrack,
    Clip,
    MidiClip,
    MidiTrack,
    Song,
    get_object_from_handle,
)
from ableton_extensions.types import NoteDescription

H = {"id": {"$b": "7"}}


def test_song_tempo_getter(fake):
    fake.set("dataModel.songGetTempo", 128.0)
    assert Song(fake, H).tempo == 128.0
    assert fake.calls[-1] == ("dataModel.songGetTempo", (H,))


def test_song_tempo_setter(fake):
    Song(fake, H).tempo = 130.0
    assert ("dataModel.songSetTempo", (H, 130.0)) in fake.calls


def test_root_note_decodes_bigint(fake):
    fake.set("dataModel.songGetRootNote", {"$b": "9"})
    assert Song(fake, H).root_note == 9


def test_scale_intervals_decode_bigint_list(fake):
    fake.set("dataModel.songGetScaleIntervals", [{"$b": "0"}, {"$b": "2"}, {"$b": "4"}])
    assert Song(fake, H).scale_intervals == [0, 2, 4]


def test_clip_name_getter(fake):
    fake.set("dataModel.clipGetName", "Drums")
    assert Clip(fake, H).name == "Drums"


def test_midiclip_notes_roundtrip(fake):
    fake.set("dataModel.midiclipGetNotes", [{"pitch": 60, "startTime": 0, "duration": 1, "velocity": 90}])
    clip = MidiClip(fake, H)
    notes = clip.notes
    assert notes[0].pitch == 60 and notes[0].velocity == 90

    clip.notes = [NoteDescription(pitch=62, start_time=1, duration=0.5)]
    method, args = fake.calls[-1]
    assert method == "dataModel.midiclipSetNotes"
    assert args[1] == [{"pitch": 62, "startTime": 1, "duration": 0.5}]


def test_track_subclass_resolution(fake):
    fake.set("dataModel.songGetTracks", [H])
    fake.set("dataModel.getObjectIsOfClass", lambda h, name: name == "MidiTrack")
    tracks = Song(fake, H).tracks
    assert isinstance(tracks[0], MidiTrack)


def test_get_object_from_handle_expected_and_cache(fake):
    a = get_object_from_handle(fake, H, MidiClip)
    b = get_object_from_handle(fake, H, MidiClip)
    assert isinstance(a, MidiClip)
    assert a is b  # cached by handle id


def test_insert_device_uses_bigint_index(fake):
    fake.set("dataModel.getObjectIsOfClass", lambda h, name: False)  # resolves to plain Device
    MidiTrack(fake, H).insert_device("Reverb", 0)
    method, args = fake.calls[-1]
    # last call is getObjectIsOfClass during resolution; find the insert call
    inserts = [c for c in fake.calls if c[0] == "dataModel.trackInsertDevice"]
    assert inserts and inserts[0][1] == (H, "Reverb", {"$b": "0"})
