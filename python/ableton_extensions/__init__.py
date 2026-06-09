# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""ableton_extensions - write Ableton Live extensions in Python (via the Bridge).

Two ways to use it:

1. Scripting (one-shot reads/writes):

    from ableton_extensions import connect
    app = connect()
    print(app.song.tempo)
    app.close()

2. An extension with context-menu actions (run with `ableton-ext run file.py`):

    from ableton_extensions import Extension, MidiClip
    app = Extension("My Tool")

    @app.context_menu("MidiClip", "Do Thing")
    def do_thing(clip): ...

    if __name__ == "__main__":
        app.run()
"""

from __future__ import annotations

from ._transport import DEFAULT_URL, Transport, bigint, unwrap_bigint
from .framework import Environment, Extension, Resources, Ui
from .model import (
    Application,
    AudioClip,
    AudioTrack,
    Chain,
    ChainMixer,
    Clip,
    ClipSlot,
    CuePoint,
    Device,
    DeviceParameter,
    DrumChain,
    DrumRack,
    MidiClip,
    MidiTrack,
    RackDevice,
    Sample,
    Scene,
    Simpler,
    Song,
    TakeLane,
    Track,
    TrackMixer,
    get_object_from_handle,
)
from .transaction import Transaction
from .types import (
    AbletonError,
    ArrangementSelection,
    BridgeConnectionError,
    BridgeTimeoutError,
    ClipSlotSelection,
    DeletedObjectError,
    DeviceParameterValueItem,
    GridQuantization,
    InvalidArgumentError,
    NoteDescription,
    WarpMarker,
    WarpMode,
    WrongTypeError,
)

__version__ = "0.0.4"


def connect(url: str = DEFAULT_URL) -> Application:
    """Connect to the Bridge and return the Application (root of the object model)."""
    t = Transport(url)
    root = t.call("dataModel.getRoot")
    return Application(t, root)


__all__ = [
    "connect", "Extension", "Ui", "Resources", "Environment", "Transaction",
    "Application", "Song", "Track", "AudioTrack", "MidiTrack", "TakeLane",
    "Clip", "MidiClip", "AudioClip", "ClipSlot", "Scene", "CuePoint",
    "Device", "DeviceParameter", "Sample", "Simpler",
    "Chain", "ChainMixer", "DrumChain", "RackDevice", "DrumRack", "TrackMixer",
    "NoteDescription", "WarpMode", "WarpMarker", "GridQuantization",
    "DeviceParameterValueItem", "ArrangementSelection", "ClipSlotSelection",
    "AbletonError", "DeletedObjectError", "WrongTypeError", "InvalidArgumentError",
    "BridgeTimeoutError", "BridgeConnectionError", "get_object_from_handle",
    "Transport", "bigint", "unwrap_bigint",
]
