"""Animation of the lyric lines on the island (pure logic, no Qt).

Three slots: the line that is leaving, the current line and the next one.
Each slot has a position in line heights (0 = the place of the current line)
and an opacity; the window only draws what this says.
"""

from __future__ import annotations

from dataclasses import dataclass

MODES = ("off", "one", "two")
DEFAULT_MODE = "off"
SLIDE_SECONDS = 0.35  # how long one line change takes
NEXT_ALPHA = 0.45  # opacity of the dim next line in the two-line mode
SHIFT_ONE = 0.5  # how far a line travels in the one-line mode, in line heights


def mode_or_default(value: object) -> str:
    return value if isinstance(value, str) and value in MODES else DEFAULT_MODE


@dataclass(frozen=True)
class LyricRow:
    text: str
    y: float  # in line heights from the place of the current line
    alpha: float


def _ease(t: float) -> float:
    return t * t * (3.0 - 2.0 * t)


class LyricsView:
    def __init__(self) -> None:
        self._mode = DEFAULT_MODE
        self._index = -1
        self._old = ""
        self._current = ""
        self._next = ""
        self._t = 1.0

    @property
    def mode(self) -> str:
        return self._mode

    def set_mode(self, mode: object) -> None:
        self._mode = mode_or_default(mode)
        self._old = ""
        self._t = 1.0

    def set_frame(self, index: int, current: str, next_line: str) -> None:
        if index != self._index or current != self._current:
            self._old = self._current
            self._t = 0.0
        self._index = index
        self._current = current
        self._next = next_line

    def tick(self, dt: float) -> None:
        if dt > 0.0 and self._t < 1.0:
            self._t = min(1.0, self._t + dt / SLIDE_SECONDS)

    def clear(self) -> None:
        self._index = -1
        self._old = ""
        self._current = ""
        self._next = ""
        self._t = 1.0

    @property
    def has_text(self) -> bool:
        if self._mode == "off":
            return False
        return bool(self._current) or (self._t < 1.0 and bool(self._old))

    @property
    def rows(self) -> tuple[LyricRow, ...]:
        if self._mode == "off":
            return ()
        two = self._mode == "two"
        if self._t >= 1.0:
            slots = [(self._current, 0.0, 1.0)]
            if two:
                slots.append((self._next, 1.0, NEXT_ALPHA))
        else:
            e = _ease(self._t)
            if two:
                slots = [
                    (self._old, -e, 1.0 - e),
                    (self._current, 1.0 - e, NEXT_ALPHA + (1.0 - NEXT_ALPHA) * e),
                    (self._next, 2.0 - e, NEXT_ALPHA * e),
                ]
            else:
                slots = [
                    (self._old, -SHIFT_ONE * e, 1.0 - e),
                    (self._current, SHIFT_ONE * (1.0 - e), e),
                ]
        return tuple(LyricRow(*slot) for slot in slots if slot[0])
