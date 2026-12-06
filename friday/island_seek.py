"""Seeking by a click on the progress bar of the open island panel. Pure logic, no Qt.

A click on the bar (or just above / below it, the bar itself is only 3 px thin) jumps
to that place of the track. The island prints a line for the main program (see
player_control.py). Music reports the new position only 0.3-1 s after a jump, so the
bar keeps the chosen position for a moment (`SeekHold`) instead of the old reading.
"""

from __future__ import annotations

import math

from friday.island_logic import smoothstep, step_toward
from friday.island_panel import PANEL_W
from friday.island_player import BAR_H, BAR_Y, COVER_TOP, TEXT_LEFT, TEXT_RIGHT
from friday.island_track import TrackInfo

BAR_LEFT = float(TEXT_LEFT)  # the bar spans the text column
BAR_RIGHT = float(PANEL_W - TEXT_RIGHT)
BAR_TOP = float(COVER_TOP + BAR_Y)  # from the top of the fully open panel
ZONE_PAD = 8.0  # px of the catching zone above and below the 3 px bar
HOVER_BAR_H = 5.0  # px: the bar while the cursor is in the zone
HOVER_SECONDS = 0.15  # the bar thickens and thins in this time
HOLD_SECONDS = 1.5  # at most this long the chosen position is shown instead of Music's
CONFIRM_TOLERANCE = 1.5  # s: Music's reading this close to the chosen place = confirmed
_LINE_PREFIX = "panel seek "


def bar_geometry(blend: float) -> tuple[float, float]:
    """(shift of the top edge in px, height in px) of the bar for a hover blend 0..1.
    The bar grows around its centre line, so it does not move."""
    t = min(max(blend, 0.0), 1.0)
    height = BAR_H + (HOVER_BAR_H - BAR_H) * t
    return -(height - BAR_H) / 2.0, height


def seekable(track: TrackInfo) -> bool:
    """Only a live track of a known length can be sought (a remembered one cannot)."""
    return track.present and track.live and track.duration > 0.0


def in_zone(x: float, y: float) -> bool:
    """Is this point of the open panel in the catching zone of the bar?"""
    return BAR_LEFT <= x <= BAR_RIGHT and BAR_TOP - ZONE_PAD <= y <= BAR_TOP + ZONE_PAD


def seek_position(x: float, duration: float) -> float:
    """The place of the track under the cursor at `x`, in seconds."""
    if duration <= 0.0:
        return 0.0
    ratio = (x - BAR_LEFT) / (BAR_RIGHT - BAR_LEFT)
    return min(max(ratio, 0.0), 1.0) * duration


def format_seek_line(seconds: float) -> str:
    """The line the island prints when the bar was clicked."""
    return f"{_LINE_PREFIX}{max(0.0, seconds):.1f}"


def parse_seek_line(line: str) -> float | None:
    """The seconds from such a line, None for any other line or a bad number."""
    if not line.startswith(_LINE_PREFIX):
        return None
    try:
        value = float(line[len(_LINE_PREFIX) :])
    except ValueError:
        return None
    if not math.isfinite(value) or value < 0.0:
        return None
    return value


class SeekHold:
    """Keeps the position the user chose until Music confirms it, at most HOLD_SECONDS."""

    def __init__(self) -> None:
        self._target: float | None = None
        self._since = 0.0

    @property
    def active(self) -> bool:
        return self._target is not None

    def start(self, target: float, now: float) -> None:
        self._target = max(0.0, target)
        self._since = now

    def clear(self) -> None:
        self._target = None

    def position(self, reading: float, now: float, playing: bool) -> float:
        """The position to show, given Music's `reading` at the time `now`."""
        if self._target is None:
            return reading
        elapsed = max(0.0, now - self._since)
        expected = self._target + (elapsed if playing else 0.0)
        if elapsed >= HOLD_SECONDS or abs(reading - expected) <= CONFIRM_TOLERANCE:
            self._target = None
            return reading
        return expected


class SeekClick:
    """Hover and click on the bar. A click counts on release, if the cursor is still in
    the zone and the press started there; like the buttons (island_buttons.ButtonState)."""

    def __init__(self) -> None:
        self._x: float | None = None  # where the cursor is in the zone, None outside it
        self._down = False
        self._armed = False
        self._p = 0.0  # hover, 0..1

    @property
    def hover(self) -> bool:
        return self._x is not None

    @property
    def blend(self) -> float:
        """0..1: how far the bar has thickened."""
        return smoothstep(self._p)

    def tick(self, dt: float) -> None:
        self._p = step_toward(self._p, 1.0 if self.hover else 0.0, dt, HOVER_SECONDS)

    def point(self, x: float | None) -> None:
        """`x` is the cursor's place along the panel while it is in the zone, else None."""
        self._x = x

    def press(self, down: bool) -> float | None:
        """Call with the state of the left mouse button after `point`. Returns the x of
        the click when it was just made, else None."""
        clicked = None
        if down and not self._down:
            self._armed = self._x is not None
        elif not down and self._down:
            if self._armed:
                clicked = self._x
            self._armed = False
        self._down = down
        return clicked
