# Ableton Extensions Python SDK | (c) XTERMINATORAPPS | https://www.xterminatorapps.shop
"""Value types, enums, and exceptions - mirror of the SDK's non-object types."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import List, Optional


class AbletonError(RuntimeError):
    """Base error for anything the host/bridge reports."""


class DeletedObjectError(AbletonError):
    """The referenced object was deleted/moved and its handle is no longer valid."""


class WrongTypeError(AbletonError):
    """A handle was resolved as the wrong type."""


class InvalidArgumentError(AbletonError):
    """The host rejected an argument (out of range, wrong shape, etc.)."""


class BridgeTimeoutError(AbletonError):
    """No reply from the bridge within the call timeout."""


class BridgeConnectionError(AbletonError):
    """Could not connect to / lost the bridge."""


def classify_error(message: str) -> AbletonError:
    """Map a host error string onto a specific exception type (best-effort).

    Note: the host returns "Invalid object reference" for BOTH a deleted handle and a wrong-type
    handle - they're indistinguishable from the message, so both map to DeletedObjectError (a stale
    handle is by far the common cause). WrongTypeError stays for explicit local type checks.
    """
    low = message.lower()
    if any(k in low for k in ("delet", "no longer", "invalid handle", "invalid object",
                              "object reference", "not found", "does not exist")):
        return DeletedObjectError(message)
    if "type" in low and any(k in low for k in ("expected", "mismatch", "different type", "not recognised", "not recognized")):
        return WrongTypeError(message)
    if any(k in low for k in ("argument", "out of range", "invalid", "must be", "expected")):
        return InvalidArgumentError(message)
    return AbletonError(message)


@dataclass
class ArrangementSelection:
    """Passed to handlers registered on `*.ArrangementSelection` scopes."""
    time_selection_start: float
    time_selection_end: float
    selected_lanes: List = field(default_factory=list)  # resolved Track/TakeLane objects


@dataclass
class ClipSlotSelection:
    """Passed to handlers registered on the `ClipSlotSelection` scope."""
    selected_clip_slots: List = field(default_factory=list)  # resolved ClipSlot objects


class WarpMode(IntEnum):
    BEATS = 0
    TONES = 1
    TEXTURE = 2
    REPITCH = 3
    COMPLEX = 4
    COMPLEX_PRO = 6


class GridQuantization(IntEnum):
    NO_GRID = 0
    EIGHT_BARS = 1
    FOUR_BARS = 2
    TWO_BARS = 3
    BAR = 4
    HALF = 5
    QUARTER = 6
    EIGHTH = 7
    SIXTEENTH = 8
    THIRTY_SECOND = 9


@dataclass
class WarpMarker:
    sample_time: float
    beat_time: float

    @classmethod
    def from_wire(cls, d: dict) -> "WarpMarker":
        return cls(sample_time=d["sampleTime"], beat_time=d["beatTime"])


@dataclass
class DeviceParameterValueItem:
    name: str
    short_name: str

    @classmethod
    def from_wire(cls, d: dict) -> "DeviceParameterValueItem":
        return cls(name=d["name"], short_name=d["shortName"])


@dataclass
class NoteDescription:
    pitch: int
    start_time: float
    duration: float
    velocity: Optional[float] = None
    muted: Optional[bool] = None
    probability: Optional[float] = None
    velocity_deviation: Optional[float] = None
    release_velocity: Optional[float] = None
    selected: Optional[bool] = None

    _FIELDS = [
        ("velocity", "velocity"),
        ("muted", "muted"),
        ("probability", "probability"),
        ("velocity_deviation", "velocityDeviation"),
        ("release_velocity", "releaseVelocity"),
        ("selected", "selected"),
    ]

    @classmethod
    def from_wire(cls, d: dict) -> "NoteDescription":
        return cls(
            pitch=d["pitch"],
            start_time=d["startTime"],
            duration=d["duration"],
            velocity=d.get("velocity"),
            muted=d.get("muted"),
            probability=d.get("probability"),
            velocity_deviation=d.get("velocityDeviation"),
            release_velocity=d.get("releaseVelocity"),
            selected=d.get("selected"),
        )

    def to_wire(self) -> dict:
        w = {"pitch": self.pitch, "startTime": self.start_time, "duration": self.duration}
        for py, wire in self._FIELDS:
            v = getattr(self, py)
            if v is not None:
                w[wire] = v
        return w
