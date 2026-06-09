# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
from ableton_extensions.types import (
    DeviceParameterValueItem,
    NoteDescription,
    WarpMarker,
    WarpMode,
)


def test_note_full_roundtrip():
    n = NoteDescription(pitch=60, start_time=1.0, duration=0.5, velocity=100, probability=0.8, muted=False)
    w = n.to_wire()
    assert w == {"pitch": 60, "startTime": 1.0, "duration": 0.5, "velocity": 100, "probability": 0.8, "muted": False}
    back = NoteDescription.from_wire(w)
    assert back.pitch == 60 and back.velocity == 100 and back.probability == 0.8
    assert back.release_velocity is None  # absent optionals stay None


def test_note_minimal_omits_none():
    n = NoteDescription(pitch=48, start_time=0.0, duration=1.0)
    assert n.to_wire() == {"pitch": 48, "startTime": 0.0, "duration": 1.0}


def test_warpmode_values():
    assert WarpMode.BEATS == 0
    assert WarpMode.COMPLEX_PRO == 6
    assert WarpMode(2) is WarpMode.TEXTURE


def test_warpmarker_and_valueitem_from_wire():
    assert WarpMarker.from_wire({"sampleTime": 1.5, "beatTime": 2.0}) == WarpMarker(1.5, 2.0)
    assert DeviceParameterValueItem.from_wire({"name": "Sine", "shortName": "Sin"}) == DeviceParameterValueItem("Sine", "Sin")
