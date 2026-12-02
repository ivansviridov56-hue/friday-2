"""Drowsy and sleep cycle for idle island eyes (ported from try-a): pure logic, no Qt."""

from __future__ import annotations

import math

from friday.eye_geometry import EyeExpression

SLEEP_AFTER = 120.0
DROWSY_SECONDS = 5.0
CLOSE_SECONDS = 1.5
WAKE_SECONDS = 0.4
DROWSY_SLEEP = 0.60
AWAKE_THRESHOLD = 0.05

DROWSY_BLINK_PERIOD = 2.5
DROWSY_BLINK_SECONDS = 0.6
DROWSY_BLINK_DEPTH = 0.72
ASLEEP_TOP_LID = 0.85
NOD_PERIOD = 4.0
NOD_DY = 0.8
SLEEP_DROP = 1.4


class EyeSleep:
    """Tracks quiet time in idle, enters drowsy blinking, falls asleep, and wakes smoothly."""

    def __init__(
        self,
        *,
        sleep_after: float = SLEEP_AFTER,
        drowsy_seconds: float = DROWSY_SECONDS,
    ) -> None:
        if sleep_after <= 0.0 or drowsy_seconds < 0.0:
            raise ValueError(
                "sleep_after must be positive and drowsy_seconds non-negative"
            )
        self._sleep_after = sleep_after
        self._drowsy_seconds = drowsy_seconds
        self.reset()

    @property
    def sleepiness(self) -> float:
        """0.0 awake .. ~0.60 drowsy .. 1.0 asleep."""
        return self._sleep

    @property
    def is_awake(self) -> bool:
        return self._sleep <= AWAKE_THRESHOLD and self._quiet < self._sleep_after

    def reset(self) -> None:
        """Immediately wake up and reset all timers."""
        self._quiet = 0.0
        self._sleep = 0.0
        self._t = 0.0

    def poke(self) -> None:
        """Reset quiet timer so the eyes wake smoothly on the next ticks."""
        self._quiet = 0.0

    def tick(
        self,
        dt: float,
        *,
        active: bool = True,
        reset_quiet: bool = False,
    ) -> None:
        if dt <= 0.0:
            return
        self._t += dt
        if not active or reset_quiet:
            self._quiet = 0.0
        else:
            self._quiet += dt

        if not active or self._quiet < self._sleep_after:
            target = 0.0
        elif self._quiet < self._sleep_after + self._drowsy_seconds:
            target = DROWSY_SLEEP
        else:
            target = 1.0

        if target > self._sleep:
            self._sleep = min(target, self._sleep + dt / CLOSE_SECONDS)
        elif target < self._sleep:
            self._sleep = max(target, self._sleep - dt / WAKE_SECONDS)

    def apply(self, expr: EyeExpression) -> EyeExpression:
        """Overlay drowsy eyelids, slow blinks, and breathing nod onto `expr`."""
        if self._sleep <= 1e-4:
            return expr

        base_lid = self._sleep * ASLEEP_TOP_LID
        blink_dip = 0.0
        if self._sleep_after <= self._quiet < self._sleep_after + self._drowsy_seconds:
            phase = (self._quiet - self._sleep_after) % DROWSY_BLINK_PERIOD
            if phase < DROWSY_BLINK_SECONDS:
                blink_dip = math.sin(math.pi * phase / DROWSY_BLINK_SECONDS)
        lid = min(0.88, base_lid + (0.85 - base_lid) * DROWSY_BLINK_DEPTH * blink_dip)

        deep = max(0.0, (self._sleep - DROWSY_SLEEP) / (1.0 - DROWSY_SLEEP))
        nod = 0.5 - 0.5 * math.cos(2.0 * math.pi * self._t / NOD_PERIOD)
        dy = expr.dy + self._sleep * SLEEP_DROP + deep * NOD_DY * nod

        left = expr.left._replace(top_lid=max(expr.left.top_lid, lid))
        right = expr.right._replace(top_lid=max(expr.right.top_lid, lid))
        return expr._replace(left=left, right=right, dy=dy)
