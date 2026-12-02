"""Organic random and double blinking for the island eyes: pure logic, no Qt."""

from __future__ import annotations

import math
import random

BLINK_MIN_GAP = 2.2
BLINK_MAX_GAP = 5.8
BLINK_DOUBLE_CHANCE = 0.22
BLINK_DOUBLE_GAP = 0.22
BLINK_SECONDS = 0.16
BLINK_DEPTH = 0.85


class OrganicBlinker:
    """Schedules natural random blinks with occasional double-blinks."""

    def __init__(self, rng: random.Random) -> None:
        self._rng = rng
        self.reset(0.0)

    def reset(self, now: float) -> None:
        self._blink_t = -1.0
        self._pending_double = False
        self._next_at = now + self._rng.uniform(BLINK_MIN_GAP, BLINK_MAX_GAP)

    def multiplier(self) -> float:
        """Height scale factor: 1.0 open .. (1 - BLINK_DEPTH) closed."""
        if self._blink_t < 0.0:
            return 1.0
        return 1.0 - BLINK_DEPTH * math.sin(math.pi * self._blink_t / BLINK_SECONDS)

    def tick(self, dt: float, now: float, *, allow: bool = True) -> None:
        if dt <= 0.0:
            return
        if self._blink_t >= 0.0:
            self._blink_t += dt
            if self._blink_t >= BLINK_SECONDS:
                self._blink_t = -1.0
                if self._pending_double:
                    self._pending_double = False
                    self._next_at = now + BLINK_DOUBLE_GAP
                else:
                    self._next_at = now + self._rng.uniform(
                        BLINK_MIN_GAP, BLINK_MAX_GAP
                    )
            return

        if not allow:
            if now >= self._next_at:
                self._next_at = now + 0.8
            return

        if now >= self._next_at:
            self._blink_t = 0.0
            self._pending_double = self._rng.random() < BLINK_DOUBLE_CHANCE
