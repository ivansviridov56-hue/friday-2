"""Judging the seek probe (pure logic): did the player really jump where we asked?"""

from __future__ import annotations

from enum import Enum

JUMP_SECONDS = 30.0  # how far the probe jumps
EDGE_SECONDS = 10.0  # never aim closer than this to the end of the track
SETTLE_SECONDS = 1.5  # how long the probe waits before it reads the position again
POLL_SECONDS = 5.0  # the probe keeps reading this long: Music may report the jump late
POLL_STEP = 0.25  # seconds between two readings
TOLERANCE = 3.0  # seconds; Music reports its position coarsely


class SeekResult(Enum):
    ACCEPTED = "accepted"
    REFUSED = "refused"  # the system said no
    IGNORED = "ignored"  # the system said yes, the position did not move
    UNKNOWN = "unknown"  # the track is too short or its length is not known


def seek_target(position: float, duration: float) -> float | None:
    """Where to jump from `position`: forward, or back near the end; None if unfit."""
    if duration < 2 * JUMP_SECONDS + EDGE_SECONDS:
        return None
    if position + JUMP_SECONDS <= duration - EDGE_SECONDS:
        return position + JUMP_SECONDS
    return max(0.0, position - JUMP_SECONDS)


def judge(
    target: float, after: float, request_sent: bool, playing: bool
) -> SeekResult:
    """`after` is the position read SETTLE_SECONDS after the request."""
    expected = target + (SETTLE_SECONDS if playing else 0.0)
    if abs(after - expected) <= TOLERANCE:
        return SeekResult.ACCEPTED
    return SeekResult.IGNORED if request_sent else SeekResult.REFUSED


def judge_samples(
    target: float,
    samples: list[tuple[float, float]],
    request_sent: bool,
    playing: bool,
) -> tuple[SeekResult, float | None]:
    """`samples` are (seconds since the request, position read then), in time order.

    Returns the verdict and, when accepted, how late the jump showed in the position.
    """
    for elapsed, position in samples:
        expected = target + (elapsed if playing else 0.0)
        if abs(position - expected) <= TOLERANCE:
            return SeekResult.ACCEPTED, elapsed
    return (SeekResult.IGNORED if request_sent else SeekResult.REFUSED), None
