# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
from ableton_extensions._transport import _is_getter, bigint, unwrap_bigint


def test_bigint_wrap():
    assert bigint(5) == {"$b": "5"}
    assert bigint(0) == {"$b": "0"}


def test_bigint_roundtrip_beyond_2_53():
    big = 9007199254740993  # 2**53 + 1, loses precision as a float
    assert unwrap_bigint(bigint(big)) == big


def test_unwrap_nested():
    wire = {"id": {"$b": "42"}, "list": [{"$b": "1"}, 2, "x"], "n": 3.5}
    assert unwrap_bigint(wire) == {"id": 42, "list": [1, 2, "x"], "n": 3.5}


def test_is_getter_true():
    for m in ("dataModel.songGetTempo", "dataModel.getRoot", "dataModel.getObjectIsOfClass",
              "dataModel.midiclipGetNotes", "dataModel.clipslotGetClip"):
        assert _is_getter(m), m


def test_is_getter_false():
    for m in ("dataModel.songSetTempo", "dataModel.trackCreateMidiClip", "dataModel.midiclipSetNotes",
              "dataModel.songDeleteTrack", "dataModel.deviceParameterSetInternalValue"):
        assert not _is_getter(m), m
