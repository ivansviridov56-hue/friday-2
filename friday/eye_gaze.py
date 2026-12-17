"""Cursor-following eye gaze for the island: pure logic, no Qt.

Turns screen cursor coordinates into smoothed normalised offsets (nx, ny) in -1..1.
Follows the cursor while active; smoothly returns to (0, 0) when inactive or after
IDLE_RETURN_SECONDS without cursor movement.
"""

from __future__ import annotations

import math

from friday.island_logic import blend_factor

SOFT_RADIUS = 45.0  # px around the eye centre for smooth transition across centre
MOVE_THRESHOLD_PX = 2.0  # ignores 1-px mouse sensor jitter
WAKE_MOVE_THRESHOLD_PX = (
    5.0  # deliberate cursor movement that wakes/interrupts idle emotions
)
IDLE_RETURN_SECONDS = 5.0
FOLLOW_RATE = 10.0  # 1/s, how fast eyes turn toward the cursor
RETURN_RATE = 6.0  # 1/s, how gently eyes return to centre


def cursor_to_gaze(
    cursor_x: float,
    cursor_y: float,
    origin_x: float,
    origin_y: float,
) -> tuple[float, float]:
    """Map cursor coordinates to a normalised gaze vector (nx, ny), magnitude <= 1."""
    dx = cursor_x - origin_x
    dy = cursor_y - origin_y
    dist = math.hypot(dx, dy)
    if dist <= 1e-6:
        return 0.0, 0.0
    strength = math.tanh(dist / SOFT_RADIUS)
    return (dx / dist) * strength, (dy / dist) * strength


class EyeGaze:
    """Tracks cursor stillness and eases the normalised eye gaze offset."""

    def __init__(self) -> None:
        self._gx = 0.0
        self._gy = 0.0
        self._cursor: tuple[float, float, float, float] | None = None
        self._last_pos: tuple[float, float] | None = None
        self._last_moved_at: float | None = None
        self._wake_pos: tuple[float, float] | None = None
        self._move_count = 0
        self._target: tuple[float, float] | None = None

    @property
    def offset(self) -> tuple[float, float]:
        return self._gx, self._gy

    @property
    def move_count(self) -> int:
        return self._move_count

    def reset(self) -> None:
        """Return immediately to neutral centre and forget previous cursor position."""
        self._gx = 0.0
        self._gy = 0.0
        self._cursor = None
        self._target = None
        self._last_pos = None
        self._last_moved_at = None
        self._wake_pos = None

    def set_cursor(
        self,
        cursor_x: float,
        cursor_y: float,
        origin_x: float,
        origin_y: float,
    ) -> None:
        # The eye origin can move while the pointer stays still.
        coords = (cursor_x, cursor_y, origin_x, origin_y)
        if coords != self._cursor:
            self._cursor = coords
            self._target = None

    def tick(self, dt: float, now: float, active: bool = True) -> None:
        tx = ty = 0.0
        timed_out = True
        if self._cursor is not None:
            cx, cy, ox, oy = self._cursor
            if self._last_pos is None:
                self._last_pos = (cx, cy)
                self._last_moved_at = now
            elif (
                math.hypot(cx - self._last_pos[0], cy - self._last_pos[1])
                >= MOVE_THRESHOLD_PX
            ):
                self._last_pos = (cx, cy)
                self._last_moved_at = now

            if self._wake_pos is None:
                self._wake_pos = (cx, cy)
            elif (
                math.hypot(cx - self._wake_pos[0], cy - self._wake_pos[1])
                >= WAKE_MOVE_THRESHOLD_PX
            ):
                self._wake_pos = (cx, cy)
                self._move_count += 1
            timed_out = (
                self._last_moved_at is None
                or (now - self._last_moved_at) >= IDLE_RETURN_SECONDS
            )
            if active and not timed_out:
                if self._target is None:
                    self._target = cursor_to_gaze(cx, cy, ox, oy)
                tx, ty = self._target

        if dt <= 0:
            return
        following = active and self._cursor is not None and not timed_out
        rate = FOLLOW_RATE if following else RETURN_RATE
        k = blend_factor(dt, rate)
        self._gx += (tx - self._gx) * k
        self._gy += (ty - self._gy) * k
        if tx == 0.0 and abs(self._gx) < 1e-4:
            self._gx = 0.0
        if ty == 0.0 and abs(self._gy) < 1e-4:
            self._gy = 0.0
