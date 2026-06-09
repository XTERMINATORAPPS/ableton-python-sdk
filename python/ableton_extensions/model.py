# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Pythonic mirror of the SDK object model.

Each object wraps a Transport + a wire-form handle. Property reads/writes and methods map to the
raw `dataModel.*` RPCs. Hand-authored from index.d.cts for v0.1 (codegen is a follow-up).
"""

from __future__ import annotations

from typing import List, Optional

from ._transport import Transport, bigint, unwrap_bigint
from .types import (
    DeviceParameterValueItem,
    GridQuantization,
    NoteDescription,
    WarpMarker,
    WarpMode,
)


class _Obj:
    def __init__(self, t: Transport, handle: dict) -> None:
        self._t = t
        self._h = handle

    def _call(self, method: str, *args):
        return self._t.call(method, self._h, *args)

    @property
    def parent(self):
        """The object's canonical parent (clip->track, device->chain/track, scene->song...), or None."""
        h = self._t.call("dataModel.getObjectCanonicalParent", self._h)
        return get_object_from_handle(self._t, h) if h is not None else None

    def __eq__(self, other) -> bool:
        return isinstance(other, _Obj) and self._h == other._h

    def __repr__(self) -> str:
        return f"<{type(self).__name__}>"


# ---- resolution helpers (pick the concrete subclass for an opaque handle) ----

def _is(t: Transport, h: dict, class_name: str) -> bool:
    return bool(t.call("dataModel.getObjectIsOfClass", h, class_name))


def _resolve_track(t: Transport, h: dict) -> "Track":
    if _is(t, h, "MidiTrack"):
        return MidiTrack(t, h)
    if _is(t, h, "AudioTrack"):
        return AudioTrack(t, h)
    return Track(t, h)


def _resolve_clip(t: Transport, h: Optional[dict]) -> "Optional[Clip]":
    if h is None:
        return None
    if _is(t, h, "MidiClip"):
        return MidiClip(t, h)
    if _is(t, h, "AudioClip"):
        return AudioClip(t, h)
    return Clip(t, h)


def _resolve_device(t: Transport, h: dict) -> "Device":
    if _is(t, h, "Simpler"):
        return Simpler(t, h)
    if _is(t, h, "DrumRackDevice"):  # DrumRack is a RackDevice subclass - check it first
        return DrumRack(t, h)
    if _is(t, h, "RackDevice"):
        return RackDevice(t, h)
    return Device(t, h)


# ---- clips ----

class Clip(_Obj):
    @property
    def name(self) -> str:
        return self._call("dataModel.clipGetName")

    @name.setter
    def name(self, value: str) -> None:
        self._call("dataModel.clipSetName", value)

    @property
    def start_time(self) -> float:
        return self._call("dataModel.clipGetStartTime")

    @property
    def end_time(self) -> float:
        return self._call("dataModel.clipGetEndTime")

    @property
    def duration(self) -> float:
        return self.end_time - self.start_time

    @property
    def start_marker(self) -> float:
        return self._call("dataModel.clipGetStartMarker")

    @property
    def end_marker(self) -> float:
        return self._call("dataModel.clipGetEndMarker")

    @property
    def looping(self) -> bool:
        return self._call("dataModel.clipGetLooping")

    @looping.setter
    def looping(self, value: bool) -> None:
        self._call("dataModel.clipSetLooping", value)

    @property
    def loop_start(self) -> float:
        return self._call("dataModel.clipGetLoopStart")

    @property
    def loop_end(self) -> float:
        return self._call("dataModel.clipGetLoopEnd")

    @property
    def color(self) -> int:
        # Typed `number` in the SDK but returned as a bigint at runtime - unwrap it.
        return unwrap_bigint(self._call("dataModel.clipGetColor"))

    @color.setter
    def color(self, value: int) -> None:
        self._call("dataModel.clipSetColor", value)

    @property
    def muted(self) -> bool:
        return self._call("dataModel.clipGetMuted")

    @muted.setter
    def muted(self, value: bool) -> None:
        self._call("dataModel.clipSetMuted", value)


class MidiClip(Clip):
    @property
    def notes(self) -> List[NoteDescription]:
        return [NoteDescription.from_wire(n) for n in self._call("dataModel.midiclipGetNotes")]

    @notes.setter
    def notes(self, notes: List[NoteDescription]) -> None:
        self._call("dataModel.midiclipSetNotes", [n.to_wire() for n in notes])


class AudioClip(Clip):
    @property
    def file_path(self) -> str:
        return self._call("dataModel.audioclipGetFilePath")

    @property
    def warping(self) -> bool:
        return self._call("dataModel.audioclipGetWarping")

    @warping.setter
    def warping(self, value: bool) -> None:
        self._call("dataModel.audioclipSetWarping", value)

    @property
    def warp_mode(self) -> WarpMode:
        return WarpMode(self._call("dataModel.audioclipGetWarpMode"))

    @warp_mode.setter
    def warp_mode(self, value: WarpMode) -> None:
        self._call("dataModel.audioclipSetWarpMode", int(value))

    @property
    def warp_markers(self) -> List[WarpMarker]:
        return [WarpMarker.from_wire(m) for m in self._call("dataModel.audioclipGetWarpMarkers")]


def _loop_to_wire(loop) -> Optional[dict]:
    if loop is None:
        return None
    return {
        "looping": loop["looping"],
        "startMarker": loop["start_marker"],
        "endMarker": loop["end_marker"],
        "loopStart": loop["loop_start"],
        "loopEnd": loop["loop_end"],
    }


def _audio_clip_args(**kwargs) -> dict:
    """Build a createAudioClip args object, dropping unset (None) keys.

    The SDK's optional fields are `T | undefined`; sending JSON `null` makes the host reject the
    call ("Failed to create clip"), so omit them entirely instead.
    """
    out = {}
    for key, value in kwargs.items():
        if key == "loopSettings":
            value = _loop_to_wire(value)
        if value is not None:
            out[key] = value
    return out


# ---- clip slot ----

class ClipSlot(_Obj):
    @property
    def clip(self) -> Optional[Clip]:
        return _resolve_clip(self._t, self._call("dataModel.clipslotGetClip"))

    def delete_clip(self) -> None:
        self._call("dataModel.clipslotDeleteClip")

    def create_midi_clip(self, length: float) -> MidiClip:
        return MidiClip(self._t, self._call("dataModel.clipslotCreateMidiClip", length))

    def create_audio_clip(self, file_path: str, is_warped: Optional[bool] = None, loop=None) -> AudioClip:
        args = _audio_clip_args(filePath=file_path, isWarped=is_warped, loopSettings=loop)
        return AudioClip(self._t, self._call("dataModel.clipslotCreateAudioClip", args))


# ---- take lane ----

class TakeLane(_Obj):
    @property
    def name(self) -> str:
        return self._call("dataModel.takelaneGetName")

    @name.setter
    def name(self, value: str) -> None:
        self._call("dataModel.takelaneSetName", value)

    @property
    def clips(self) -> List[Clip]:
        return [_resolve_clip(self._t, h) for h in self._call("dataModel.takelaneGetClips")]

    def create_midi_clip(self, start_time: float, duration: float) -> MidiClip:
        return MidiClip(self._t, self._call("dataModel.takelaneCreateMidiClip", start_time, duration))

    def create_audio_clip(self, file_path: str, start_time: float, duration: Optional[float] = None,
                          is_warped: Optional[bool] = None, loop=None) -> AudioClip:
        args = _audio_clip_args(filePath=file_path, startTime=start_time, duration=duration,
                                isWarped=is_warped, loopSettings=loop)
        return AudioClip(self._t, self._call("dataModel.takelaneCreateAudioClip", args))


# ---- device parameter / device ----

class DeviceParameter(_Obj):
    @property
    def name(self) -> str:
        return self._call("dataModel.deviceParameterGetName")

    @property
    def min(self) -> float:
        return self._call("dataModel.deviceParameterGetInternalMin")

    @property
    def max(self) -> float:
        return self._call("dataModel.deviceParameterGetInternalMax")

    @property
    def is_quantized(self) -> bool:
        return self._call("dataModel.deviceParameterGetIsQuantized")

    @property
    def default_value(self) -> float:
        return self._call("dataModel.deviceParameterGetDefaultValue")

    @property
    def value_items(self) -> List[DeviceParameterValueItem]:
        return [DeviceParameterValueItem.from_wire(i) for i in self._call("dataModel.deviceParameterGetValueItems")]

    def get_value(self) -> float:
        return self._call("dataModel.deviceParameterGetInternalValue")

    def set_value(self, value: float) -> None:
        self._call("dataModel.deviceParameterSetInternalValue", value)

    @property
    def value(self) -> float:
        return self.get_value()

    @value.setter
    def value(self, v: float) -> None:
        self.set_value(v)


class Device(_Obj):
    @property
    def name(self) -> str:
        return self._call("dataModel.deviceGetName")

    @property
    def parameters(self) -> List[DeviceParameter]:
        return [DeviceParameter(self._t, h) for h in self._call("dataModel.deviceGetParameters")]


class Sample(_Obj):
    @property
    def file_path(self) -> str:
        return self._call("dataModel.sampleGetFilePath")


class Simpler(Device):
    @property
    def sample(self) -> Optional[Sample]:
        h = self._call("dataModel.simplerGetSample")
        return Sample(self._t, h) if h is not None else None

    def replace_sample(self, file_path: str) -> Sample:
        return Sample(self._t, self._call("dataModel.simplerReplaceSample", file_path))


class ChainMixer(_Obj):
    @property
    def volume(self) -> DeviceParameter:
        return DeviceParameter(self._t, self._call("dataModel.chainmixerdeviceGetVolume"))

    @property
    def panning(self) -> DeviceParameter:
        return DeviceParameter(self._t, self._call("dataModel.chainmixerdeviceGetPanning"))

    @property
    def sends(self) -> List[DeviceParameter]:
        return [DeviceParameter(self._t, h) for h in self._call("dataModel.chainmixerdeviceGetSends")]


class Chain(_Obj):
    @property
    def devices(self) -> List[Device]:
        return [_resolve_device(self._t, h) for h in self._call("dataModel.chainGetDevices")]

    @property
    def mixer(self) -> ChainMixer:
        return ChainMixer(self._t, self._call("dataModel.chainGetMixerDevice"))

    def insert_device(self, device_name: str, index: int) -> Device:
        return _resolve_device(self._t, self._call("dataModel.chainInsertDevice", device_name, bigint(index)))

    def delete_device(self, device: Device) -> None:
        self._call("dataModel.chainDeleteDevice", device._h)

    def duplicate_device(self, device: Device) -> Device:
        return _resolve_device(self._t, self._call("dataModel.chainDuplicateDevice", device._h))


class DrumChain(Chain):
    @property
    def receiving_note(self) -> int:
        return unwrap_bigint(self._call("dataModel.drumchainGetReceivingNote"))

    @receiving_note.setter
    def receiving_note(self, value: int) -> None:
        self._call("dataModel.drumchainSetReceivingNote", bigint(value))


class RackDevice(Device):
    @property
    def chains(self) -> List[Chain]:
        return [Chain(self._t, h) for h in self._call("dataModel.rackdeviceGetChains")]

    def insert_chain(self, index: int) -> Chain:
        return Chain(self._t, self._call("dataModel.rackdeviceInsertChain", bigint(index)))


class DrumRack(RackDevice):
    @property
    def chains(self) -> List[DrumChain]:
        return [DrumChain(self._t, h) for h in self._call("dataModel.rackdeviceGetChains")]


# ---- mixer ----

class TrackMixer(_Obj):
    @property
    def volume(self) -> DeviceParameter:
        return DeviceParameter(self._t, self._call("dataModel.mixerdeviceGetVolume"))

    @property
    def panning(self) -> DeviceParameter:
        return DeviceParameter(self._t, self._call("dataModel.mixerdeviceGetPanning"))

    @property
    def sends(self) -> List[DeviceParameter]:
        return [DeviceParameter(self._t, h) for h in self._call("dataModel.mixerdeviceGetSends")]


# ---- tracks ----

class Track(_Obj):
    @property
    def name(self) -> str:
        return self._call("dataModel.trackGetName")

    @name.setter
    def name(self, value: str) -> None:
        self._call("dataModel.trackSetName", value)

    @property
    def mute(self) -> bool:
        return self._call("dataModel.trackGetMute")

    @mute.setter
    def mute(self, value: bool) -> None:
        self._call("dataModel.trackSetMute", value)

    @property
    def solo(self) -> bool:
        return self._call("dataModel.trackGetSolo")

    @solo.setter
    def solo(self, value: bool) -> None:
        self._call("dataModel.trackSetSolo", value)

    @property
    def muted_via_solo(self) -> bool:
        return self._call("dataModel.trackGetMutedViaSolo")

    @property
    def arm(self) -> bool:
        return self._call("dataModel.trackGetArm")

    @arm.setter
    def arm(self, value: bool) -> None:
        self._call("dataModel.trackSetArm", value)

    @property
    def group_track(self) -> Optional["Track"]:
        h = self._call("dataModel.trackGetGroupTrack")
        return _resolve_track(self._t, h) if h is not None else None

    @property
    def clip_slots(self) -> List[ClipSlot]:
        return [ClipSlot(self._t, h) for h in self._call("dataModel.trackGetClipSlots")]

    @property
    def take_lanes(self) -> List[TakeLane]:
        return [TakeLane(self._t, h) for h in self._call("dataModel.trackGetTakeLanes")]

    @property
    def arrangement_clips(self) -> List[Clip]:
        return [_resolve_clip(self._t, h) for h in self._call("dataModel.trackGetArrangementClips")]

    @property
    def devices(self) -> List[Device]:
        return [_resolve_device(self._t, h) for h in self._call("dataModel.trackGetDevices")]

    @property
    def mixer(self) -> TrackMixer:
        return TrackMixer(self._t, self._call("dataModel.trackGetMixerDevice"))

    def create_take_lane(self) -> TakeLane:
        return TakeLane(self._t, self._call("dataModel.trackCreateTakeLane"))

    def insert_device(self, device_name: str, index: int) -> Device:
        return _resolve_device(self._t, self._call("dataModel.trackInsertDevice", device_name, bigint(index)))

    def delete_device(self, device: Device) -> None:
        self._call("dataModel.trackDeleteDevice", device._h)

    def duplicate_device(self, device: Device) -> Device:
        return _resolve_device(self._t, self._call("dataModel.trackDuplicateDevice", device._h))

    def delete_clip(self, clip: Clip) -> None:
        self._call("dataModel.trackDeleteClip", clip._h)

    def clear_clips_in_range(self, start_time: float, end_time: float) -> None:
        self._call("dataModel.trackClearClipsInRange", start_time, end_time)


class MidiTrack(Track):
    def create_midi_clip(self, start_time: float, duration: float) -> MidiClip:
        return MidiClip(self._t, self._call("dataModel.trackCreateMidiClip", start_time, duration))


class AudioTrack(Track):
    def create_audio_clip(self, file_path: str, start_time: float, duration: Optional[float] = None,
                          is_warped: Optional[bool] = None, loop=None) -> AudioClip:
        args = _audio_clip_args(filePath=file_path, startTime=start_time, duration=duration,
                                isWarped=is_warped, loopSettings=loop)
        return AudioClip(self._t, self._call("dataModel.trackCreateAudioClip", args))


# ---- scene / cue point ----

class Scene(_Obj):
    @property
    def name(self) -> str:
        return self._call("dataModel.sceneGetName")

    @name.setter
    def name(self, value: str) -> None:
        self._call("dataModel.sceneSetName", value)

    @property
    def tempo(self) -> float:
        return self._call("dataModel.sceneGetTempo")

    @property
    def signature_numerator(self) -> int:
        return self._call("dataModel.sceneGetSignatureNumerator")

    @property
    def signature_denominator(self) -> int:
        return self._call("dataModel.sceneGetSignatureDenominator")


class CuePoint(_Obj):
    @property
    def time(self) -> float:
        return self._call("dataModel.cuePointGetTime")

    @property
    def name(self) -> str:
        return self._call("dataModel.cuePointGetName")

    @name.setter
    def name(self, value: str) -> None:
        self._call("dataModel.cuePointSetName", value)


# ---- song / application ----

class Song(_Obj):
    @property
    def tracks(self) -> List[Track]:
        return [_resolve_track(self._t, h) for h in self._call("dataModel.songGetTracks")]

    @property
    def return_tracks(self) -> List[Track]:
        return [_resolve_track(self._t, h) for h in self._call("dataModel.songGetReturnTracks")]

    @property
    def main_track(self) -> Track:
        return _resolve_track(self._t, self._call("dataModel.songGetMainTrack"))

    @property
    def scenes(self) -> List[Scene]:
        return [Scene(self._t, h) for h in self._call("dataModel.songGetScenes")]

    @property
    def cue_points(self) -> List[CuePoint]:
        return [CuePoint(self._t, h) for h in self._call("dataModel.songGetCuePoints")]

    @property
    def tempo(self) -> float:
        return self._call("dataModel.songGetTempo")

    @tempo.setter
    def tempo(self, value: float) -> None:
        self._call("dataModel.songSetTempo", value)

    @property
    def grid_quantization(self) -> GridQuantization:
        return GridQuantization(self._call("dataModel.songGetGridQuantization"))

    @property
    def grid_is_triplet(self) -> bool:
        return self._call("dataModel.songGetGridIsTriplet")

    @property
    def root_note(self) -> int:
        return unwrap_bigint(self._call("dataModel.songGetRootNote"))

    @property
    def scale_name(self) -> str:
        return self._call("dataModel.songGetScaleName")

    @property
    def scale_mode(self) -> bool:
        return self._call("dataModel.songGetScaleMode")

    @property
    def scale_intervals(self) -> List[int]:
        return unwrap_bigint(self._call("dataModel.songGetScaleIntervals"))

    def create_audio_track(self) -> AudioTrack:
        return AudioTrack(self._t, self._call("dataModel.songCreateAudioTrack"))

    def create_midi_track(self) -> MidiTrack:
        return MidiTrack(self._t, self._call("dataModel.songCreateMidiTrack"))

    def create_scene(self, index: int) -> Scene:
        return Scene(self._t, self._call("dataModel.songCreateScene", bigint(index)))

    def delete_track(self, track: Track) -> None:
        self._call("dataModel.songDeleteTrack", track._h)

    def delete_scene(self, scene: Scene) -> None:
        self._call("dataModel.songDeleteScene", scene._h)

    def duplicate_track(self, track: Track) -> Track:
        return _resolve_track(self._t, self._call("dataModel.songDuplicateTrack", track._h))

    def duplicate_scene(self, scene: Scene) -> Scene:
        return Scene(self._t, self._call("dataModel.songDuplicateScene", scene._h))

    def create_cue_point(self, time: float) -> CuePoint:
        return CuePoint(self._t, self._call("dataModel.songCreateCuePoint", time))

    def delete_cue_point(self, cue_point: CuePoint) -> None:
        self._call("dataModel.songDeleteCuePoint", cue_point._h)


class Application(_Obj):
    @property
    def song(self) -> Song:
        return Song(self._t, self._call("dataModel.rootGetSong"))

    @property
    def transport(self) -> Transport:
        return self._t

    @property
    def ui(self):
        """UI services (modal, progress) for the scripting path. See framework.Ui."""
        from .framework import Ui
        return Ui(self._t)

    @property
    def resources(self):
        """Resource services (render_pre_fx_audio, import_into_project). See framework.Resources."""
        from .framework import Resources
        return Resources(self._t)

    @property
    def environment(self):
        """Host environment (storage/temp dirs, language). See framework.Environment."""
        from .framework import Environment
        return Environment(self._t)

    def transaction(self):
        """Context manager that batches buffered mutations into one undo step.

            with app.transaction():
                ...mutations...
        """
        from .transaction import Transaction
        return Transaction(self._t)

    def execute_command(self, command_id: str, *args) -> None:
        """Programmatically invoke a command registered by this client (commands.executeCommand)."""
        self._t.call("commands.executeCommand", command_id, *args)

    def close(self) -> None:
        self._t.close()


# ---- handle resolution (registry + cache) ----

# SDK className -> Python class (concrete classes returned by getObjectIsOfClass)
CLASS_REGISTRY = {
    "Song": Song,
    "AudioTrack": AudioTrack,
    "MidiTrack": MidiTrack,
    "AudioClip": AudioClip,
    "MidiClip": MidiClip,
    "ClipSlot": ClipSlot,
    "TakeLane": TakeLane,
    "DeviceParameter": DeviceParameter,
    "Sample": Sample,
    "Simpler": Simpler,
    "DrumChain": DrumChain,
    "DrumRackDevice": DrumRack,  # must precede "RackDevice" so drum racks resolve to DrumRack
    "RackDevice": RackDevice,
    "ChainMixerDevice": ChainMixer,
    "MixerDevice": TrackMixer,
    "Scene": Scene,
    "CuePoint": CuePoint,
    "Application": Application,
}

# context-menu scope -> Python class (object scopes)
SCOPE_CLASS = {
    "AudioClip": AudioClip,
    "MidiClip": MidiClip,
    "AudioTrack": AudioTrack,
    "MidiTrack": MidiTrack,
    "ClipSlot": ClipSlot,
    "Scene": Scene,
    "Simpler": Simpler,
    "Sample": Sample,
    "DrumRack": DrumRack,
}


def _handle_key(handle: dict):
    try:
        return handle["id"]["$b"]
    except Exception:
        return id(handle)


def get_object_from_handle(t: Transport, handle, expected=None):
    """Resolve a wire-form handle into a typed model object (cached by handle id)."""
    if handle is None:
        return None
    cache = t._obj_cache
    key = _handle_key(handle)
    cached = cache.get(key)
    if cached is not None and (expected is None or isinstance(cached, expected)):
        return cached
    if expected is not None:
        obj = expected(t, handle)
    else:
        obj = None
        for class_name, cls in CLASS_REGISTRY.items():
            if t.call("dataModel.getObjectIsOfClass", handle, class_name):
                obj = cls(t, handle)
                break
        if obj is None:
            obj = _Obj(t, handle)
    cache[key] = obj
    return obj
