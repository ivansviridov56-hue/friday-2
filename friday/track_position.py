"""Current playback position of a track, from a Windows media timeline snapshot.

Windows reports the position only at the moment of an event (start, pause,
seek, track change) together with the time of that event. While the track
plays, the position is advanced by the clock (pure logic, no I/O).
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TimelineSnapshot:
    """One reading of the media timeline.

    position and duration are in seconds, updated_at is a UTC timestamp in
    seconds, duration 0 means unknown.
    """

    position: float
    updated_at: float
    duration: float
    playing: bool


def current_position(snapshot: TimelineSnapshot, now: float) -> float:
    """Return the position in seconds at the moment `now` (a UTC timestamp)."""
    position = snapshot.position
    if snapshot.playing:
        position += max(0.0, now - snapshot.updated_at)
    if snapshot.duration > 0:
        position = min(position, snapshot.duration)
    return max(0.0, position)
