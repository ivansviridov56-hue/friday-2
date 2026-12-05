"""The track shown in the island panel: its data, the stdin line and the running position.

Pure logic, no Qt. Titles are never logged.
"""

from __future__ import annotations

import base64
import binascii
import math
from dataclasses import dataclass

MAX_TRACK_CHARS = 200  # characters kept of a title or an artist
MAX_TRACK_PAYLOAD = 1200  # base64 characters accepted per text


@dataclass(frozen=True)
class TrackInfo:
    title: str
    artist: str
    playing: bool
    position: float  # seconds, at the moment the line arrived
    duration: float  # seconds, 0 = unknown
    live: bool = True  # False: Music shows nothing now, this is the last track seen

    @property
    def present(self) -> bool:
        return bool(self.title)


NO_TRACK = TrackInfo("", "", False, 0.0, 0.0)


def position_after(track: TrackInfo, elapsed: float) -> float:
    """Playback position `elapsed` seconds after the line arrived."""
    position = track.position + (max(0.0, elapsed) if track.playing else 0.0)
    if track.duration > 0.0:
        position = min(position, track.duration)
    return max(0.0, position)


def _encode(text: str) -> str:
    if not text:
        return "-"
    return base64.b64encode(text[:MAX_TRACK_CHARS].encode("utf-8")).decode("ascii")


def _decode(payload: str) -> str | None:
    if payload == "-":
        return ""
    if len(payload) > MAX_TRACK_PAYLOAD:
        return None
    try:
        return base64.b64decode(payload, validate=True).decode("utf-8")
    except (binascii.Error, ValueError):
        return None


def format_track_arg(track: TrackInfo) -> str:
    """The argument of the `track` stdin line: \"-\" for no track, else
    \"<flag> <position> <duration> <title> <artist>\" (texts in base64); the flag is
    1 = playing, 0 = paused, 2 = not live (the last track seen)."""
    if not track.present:
        return "-"
    flag = (1 if track.playing else 0) if track.live else 2
    return (
        f"{flag} {track.position:.1f} {track.duration:.1f} "
        f"{_encode(track.title)} {_encode(track.artist)}"
    )


def _seconds(text: str) -> float | None:
    try:
        value = float(text)
    except ValueError:
        return None
    return value if math.isfinite(value) and 0.0 <= value <= 86400.0 else None


def parse_track_arg(arg: str) -> TrackInfo | None:
    """A TrackInfo from the line's argument (NO_TRACK for \"-\"), None when invalid."""
    parts = arg.split()
    if parts == ["-"]:
        return NO_TRACK
    if len(parts) != 5 or parts[0] not in ("0", "1", "2"):
        return None
    position, duration = _seconds(parts[1]), _seconds(parts[2])
    title, artist = _decode(parts[3]), _decode(parts[4])
    if position is None or duration is None or not title or artist is None:
        return None
    return TrackInfo(
        title, artist, parts[0] == "1", position, duration, live=parts[0] != "2"
    )
