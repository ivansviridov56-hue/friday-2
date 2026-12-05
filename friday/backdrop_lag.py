"""Delays the outline given to the glass backdrop (Mica only).

Windows applies the composition clip on the next DWM frame, while Qt draws the
island body a frame later, so during a fast resize the blurred wallpaper runs
ahead of the body. Feeding the backdrop an older outline lines them up again.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Mapping, Sequence

Point = tuple[float, float]

LAG_ENV = "FRIDAY_ISLAND_BACKDROP_LAG"
DEFAULT_LAG_FRAMES = 2
MAX_LAG_FRAMES = 6
# Only the wallpaper brush (Mica) shows the problem; Acrylic and Gloss stay as checked.
LAGGED_KINDS: frozenset[str] = frozenset({"wallpaper"})


def clamp_lag(value: int) -> int:
    return max(0, min(MAX_LAG_FRAMES, value))


def lag_from_env(env: Mapping[str, str]) -> int:
    raw = env.get(LAG_ENV, "").strip()
    try:
        return clamp_lag(int(raw))
    except ValueError:
        return DEFAULT_LAG_FRAMES


class OutlineLag:
    """Remembers the last outlines and returns the one `frames` frames old."""

    def __init__(self, frames: int = DEFAULT_LAG_FRAMES) -> None:
        self._frames = clamp_lag(frames)
        self._history: deque[Sequence[Point]] = deque(maxlen=self._frames + 1)

    @property
    def frames(self) -> int:
        return self._frames

    def push(self, outline: Sequence[Point]) -> Sequence[Point]:
        """Store the newest outline (it must not be mutated later) and return the delayed one."""
        self._history.append(outline)
        return self._history[0]
